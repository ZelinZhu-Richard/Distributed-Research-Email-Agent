# Dashboard textures

The paper behind each email and the linen desk behind the page are [Canvas UI](https://canvasui.dev)'s
Canvas component, in its framework-free build. `canvasui/CanvasVanilla.ts` is copied unchanged from
`https://canvasui.dev/r/canvas-vanilla.json`; `effects.ts` sets the two textures up.

You don't need Node to run the dashboard: the built file, `src/web/static/effects.js`, is committed.
To change a texture, edit `effects.ts`, then rebuild:

```bash
cd frontend
npm install
npm run build
```

Without WebGL2 the dashboard keeps its plain colors.

Licenses: Canvas UI is MIT with the Commons Clause, so use it freely but don't resell the components
themselves. Its paper texture is adapted from Paper Shaders (Apache-2.0).
