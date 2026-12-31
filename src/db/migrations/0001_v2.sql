-- V2 uses new table names, so a V1 database is left untouched.

CREATE TABLE organizations (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name       TEXT NOT NULL,
    domain     TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sources (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    url             TEXT NOT NULL UNIQUE,
    kind            TEXT NOT NULL,
    error           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE contacts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    source_id       UUID REFERENCES sources(id) ON DELETE SET NULL,
    added_by_hand   BOOLEAN NOT NULL DEFAULT FALSE,
    kind            TEXT NOT NULL,
    full_name       TEXT NOT NULL,
    title           TEXT,
    email           TEXT,
    email_trust     TEXT CHECK (email_trust IN ('by_hand', 'matched', 'unmatched')),
    profile_url     TEXT,
    notes           TEXT,
    goal_id         TEXT,
    fit_score       SMALLINT,
    fit_reason      TEXT,
    status          TEXT NOT NULL DEFAULT 'found' CHECK (status IN (
                        'found', 'researched', 'assessed', 'selected', 'ready',
                        'in_drafts', 'sent',
                        'not_a_fit', 'needs_attention', 'bounced', 'dropped')),
    status_reason   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX contacts_person ON contacts (organization_id, lower(full_name));
CREATE UNIQUE INDEX contacts_email ON contacts (lower(email)) WHERE email IS NOT NULL;
CREATE INDEX contacts_status ON contacts (status);

CREATE FUNCTION touch_contact() RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER contacts_touch BEFORE UPDATE ON contacts
    FOR EACH ROW EXECUTE FUNCTION touch_contact();

CREATE TABLE evidence (
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    source_id  TEXT NOT NULL,
    url        TEXT NOT NULL,
    content    TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (contact_id, source_id)
);

CREATE TABLE messages (
    contact_id UUID PRIMARY KEY REFERENCES contacts(id) ON DELETE CASCADE,
    goal_id    TEXT NOT NULL,
    ask        TEXT NOT NULL,
    angle      TEXT NOT NULL,
    subject    TEXT NOT NULL,
    body       TEXT NOT NULL,
    claims     JSONB NOT NULL,
    problems   JSONB NOT NULL,
    written_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per contact, ever: this is what makes a second email impossible.
CREATE TABLE deliveries (
    contact_id      UUID PRIMARY KEY REFERENCES contacts(id) ON DELETE CASCADE,
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    route           TEXT NOT NULL CHECK (route IN ('draft', 'auto')),
    status          TEXT NOT NULL CHECK (status IN ('started', 'done', 'failed', 'unknown')),
    error           TEXT,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX deliveries_recent ON deliveries (started_at);

CREATE TABLE suppressions (
    email      TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE jobs (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    kind         TEXT NOT NULL,
    target_id    UUID NOT NULL,
    priority     SMALLINT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'queued'
                     CHECK (status IN ('queued', 'running', 'done', 'dead')),
    attempts     INT NOT NULL DEFAULT 0,
    run_after    TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_token  UUID,
    leased_until TIMESTAMPTZ,
    last_error   TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (kind, target_id)
);
CREATE INDEX jobs_ready ON jobs (priority, created_at) WHERE status IN ('queued', 'running');
