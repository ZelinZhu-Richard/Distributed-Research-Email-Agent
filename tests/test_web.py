import socket

import pytest
from aiohttp import web
from yarl import URL

from src.config import Settings
from src.errors import PermanentError, RetryableError
from src.scraper.client import PublicOnlyResolver, WebClient
from src.scraper.html import email_matches_name, is_public_url, parse_page
from src.scraper.papers import recent_papers


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr("src.scraper.client.random.uniform", lambda a, b: 0)


@pytest.mark.parametrize(
    "email, name, expected",
    [
        ("jane.doe@u.edu", "Jane Doe", True),
        ("jdoe@u.edu", "Jane Q. Doe", True),
        ("doej@u.edu", "Jane Doe", True),
        ("jane@startup.com", "Jane Doe", True),
        ("li@u.edu", "Wei Li", True),
        ("nunez@u.edu", "José Núñez", True),
        ("bob.smith@u.edu", "Jane Doe", False),
        ("info@startup.com", "Jane Doe", False),
        ("liam@u.edu", "Wei Li", False),
    ],
)
def test_email_matches_name(email, name, expected):
    assert email_matches_name(email, name) is expected


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://cs.duke.edu/x", True),
        ("http://localhost/x", False),
        ("http://127.0.0.1/x", False),
        ("http://169.254.169.254/latest", False),
        ("http://10.0.0.1/", False),
        ("http://[::1]/", False),
        ("file:///etc/passwd", False),
        ("http://printer.local/", False),
        ("http://router/", False),
        ("http://localhost./", False),
        ("http://127.0.0.1./", False),
        ("http://127.1/", False),
        ("http://0x7f.0.0.1/", False),
        ("http://2130706433/", False),
        ("http://１２７.０.０.１/", False),  # full-width 127.0.0.1
        ("http://[::ffff:127.0.0.1]/", False),
        ("http://[64:ff9b::7f00:1]/", False),
        ("http://224.0.0.1/", False),
        ("http://8.8.8.8/", True),
        ("https://0xdeadbeef.com/", True),
    ],
)
def test_is_public_url(url, expected):
    assert is_public_url(url) is expected


@pytest.fixture
def fake_dns(monkeypatch):
    """Point names at chosen addresses: ``fake_dns['evil.example.com'] = ['127.0.0.1']``."""
    names: dict[str, list[str]] = {}
    real_lookup = socket.getaddrinfo

    def lookup(host, port, family=0, type=0, proto=0, flags=0):
        if host not in names:
            return real_lookup(host, port, family, type, proto, flags)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in names[host]]

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    return names


async def guarded_fetch(url):
    client = WebClient(Settings(_env_file=None, allow_private_hosts=False))
    await client.open()
    try:
        return await client.fetch(url)
    finally:
        await client.close()


@pytest.mark.parametrize("addresses", [["127.0.0.1"], ["93.184.215.14", "127.0.0.1"]])
async def test_names_that_resolve_to_private_addresses_are_refused(site, fake_dns, addresses):
    fake_dns["evil.example.com"] = addresses
    with pytest.raises(PermanentError, match="non-public"):
        await guarded_fetch(f"http://evil.example.com:{URL(site.url).port}/x")
    assert site.hits == []  # not even robots.txt


async def test_redirects_to_private_names_are_refused(site, fake_dns, monkeypatch):
    # Pretend this machine is the public internet, so the first hop is allowed.
    monkeypatch.setattr("src.scraper.client.is_public_address", lambda ip: ip == "127.0.0.1")
    port = URL(site.url).port
    fake_dns["good.example.com"] = ["127.0.0.1"]
    fake_dns["evil.example.com"] = ["10.0.0.1"]
    site.pages["/x"] = lambda: web.Response(
        status=302, headers={"Location": f"http://evil.example.com:{port}/secret"}
    )
    with pytest.raises(PermanentError, match="evil.example.com is 10.0.0.1"):
        await guarded_fetch(f"http://good.example.com:{port}/x")
    assert site.hits == ["/robots.txt", "/x"]


async def test_resolver_returns_only_the_addresses_it_checked(fake_dns):
    fake_dns["good.example.com"] = ["93.184.215.14"]
    found = await PublicOnlyResolver().resolve("good.example.com", 443)
    assert [a["host"] for a in found] == ["93.184.215.14"]


def test_parse_page_finds_links_emails_and_next_page():
    page = parse_page(
        "<nav><a href='/home'>Home</a></nav><a href='/p/jane'>Jane</a>"
        "<a href='mailto:Jane@U.edu?subject=hi'>mail</a> bob [at] u [dot] edu"
        "<script>evil@x.com</script><footer><a href='?page=2'>Next</a></footer>",
        "https://u.edu/people",
    )
    assert page.links == {"https://u.edu/p/jane"}
    assert page.emails == {"jane@u.edu", "bob@u.edu"}
    assert page.next_url == "https://u.edu/people?page=2"
    assert "<https://u.edu/p/jane>" in page.linked_text


async def test_fetch_follows_redirects(web_client, site):
    site.pages["/old"] = lambda: web.Response(status=302, headers={"Location": "/new"})
    site.pages["/new"] = "<p>Hello</p>"
    page = await web_client.fetch(site.url + "/old")
    assert page.text == "Hello" and page.url.endswith("/new")


async def test_robots_txt_is_obeyed(web_client, site):
    site.pages["/robots.txt"] = web.Response(text="User-agent: *\nDisallow: /private")
    site.pages["/private"] = "<p>secret</p>"
    with pytest.raises(PermanentError, match="robots"):
        await web_client.fetch(site.url + "/private")
    assert "/private" not in site.hits


async def test_private_addresses_are_refused(site):
    client = WebClient(Settings(_env_file=None, allow_private_hosts=False))
    await client.open()
    with pytest.raises(PermanentError, match="non-public"):
        await client.fetch(site.url + "/x")
    await client.close()
    assert site.hits == []


async def test_server_errors_are_retryable_and_bounded(web_client, site):
    site.pages["/x"] = lambda: web.Response(status=503)
    with pytest.raises(RetryableError):
        await web_client.fetch(site.url + "/x")
    assert site.hits.count("/x") == 3


async def test_missing_pages_and_pdfs_are_permanent(web_client, site):
    site.pages["/pdf"] = lambda: web.Response(body=b"%PDF", content_type="application/pdf")
    for path in ("/missing", "/pdf"):
        with pytest.raises(PermanentError):
            await web_client.fetch(site.url + path)


async def test_large_page_is_read_completely(web_client, site):
    site.pages["/big"] = "<p>" + "word " * 100_000 + "THE END</p>"
    assert (await web_client.fetch(site.url + "/big")).text.endswith("THE END")


def _author(name, school, id_="A1"):
    return {"id": id_, "display_name": name, "last_known_institutions": [{"display_name": school}]}


@pytest.mark.parametrize(
    "authors, found",
    [
        ([_author("Jane Doe", "Duke University")], True),
        ([_author("Jane Doe", "University of Oslo")], False),
        ([_author("Jane Doe", "Duke University"), _author("Jane Doe", "Duke University")], False),
        ([_author("Janet Doe", "Duke University")], False),
    ],
)
async def test_papers_only_when_the_author_is_certain(web_client, site, authors, found):
    site.pages["/authors"] = lambda: web.json_response({"results": authors})
    site.pages["/works"] = lambda: web.json_response(
        {"results": [{"title": "Drift", "publication_year": 2026}]}
    )
    papers = await recent_papers(web_client, "k", "Jane Doe", "cs.duke.edu", "Duke CS", site.url)
    assert (papers == "Recent papers:\nDrift (2026)") is found


async def test_api_key_never_appears_in_errors(web_client, site):
    with pytest.raises(RetryableError) as caught:
        await recent_papers(web_client, "SECRET", "Jane Doe", "duke.edu", "Duke", site.url)
    assert "SECRET" not in str(caught.value)
