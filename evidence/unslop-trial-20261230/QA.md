# Hero navigation refinement, 30 December 2026

Base: 38f694e. Narrow polish of the existing design, not a redesign. No changes to case inventory, PDF, 3D room, models, project image assets or public deployment.

Before: in a fresh Chromium context at 390 × 844, the 3D room link ended at y=901px and its text was 11.2px. At 320 × 740, the link ended at y=852px. The Keyform preview was a passive div. After: room link bottom y=594 and 595 respectively; text 14px. Keyform image became a native, keyboard-focusable link with the same demo destination as the original button, localized accessible name, clear indicator and focus outline. Utility links precede the image at mobile widths. The screenshot is consequently partly below the fold at the smallest widths, but the room link is visible. Intro text shortened without adding claims.

The user requested testing Unslop and Ponytail. Applied their documented review and minimal-change principles without installing plugins or copying their code. Unslop by Damir Sokolovsky (https://github.com/heydamir/unslop); Ponytail (https://github.com/DietrichGebert/ponytail). Existing engineering practices were kept and targeted checks were written before the final pass.

Build: npm ci (locked dependencies), npm run build; 14 production static page entries, TypeScript check passed. The native 3D route remains present separately. The build retains one published generation of hashed assets by existing design.

Test: node scripts/qa-hero-navigation.mjs http://127.0.0.1:5193/ with production docs served and isolated headless Chromium. 338 assertions passed across 18 viewport/theme/language combinations plus checks of native navigation without JS. The test targets the hero accessible links, size, tab order/focus, actual image decode, language, showcase keyboard, catalog filters/reset and absence of document overflow/page errors. Keyform link navigation used an intercepted response to avoid external requests; room route was actually served locally without JS. This does not verify the 3D renderer, actual physical touch devices, Firefox/Safari, or a screen reader.

See matrix.json for the recorded coordinates. Public site remains unchanged.
