# Security

## Reporting a problem

Please report security issues privately through
[GitHub's private vulnerability reporting](https://github.com/jaygoneelz/jobs-dashboard/security/advisories/new),
not in a public issue. Expect a reply within a week. Fixes are released as soon as they're ready, and reporters are credited unless they'd rather not be.

## What the site does to stay safe

- **Static only.** No server, accounts, database or cookies. Nothing you enter is sent anywhere.
- **Your CV stays on your device.** PDFs and Word files are read in your browser. pdf.js runs with font code generation off (`isEvalSupported: false`), files over 10 MB are refused, and only the first 20 pages are read. Only the extracted skills and level are kept, in your browser's storage.
- **Content Security Policy.** Scripts, styles, fonts, workers and data all load from this site only. No inline scripts, no `eval`, no plugins, no forms posting anywhere. Third-party libraries are copied into `docs/vendor/`, not loaded from CDNs.
- **Framing blocked.** The page hides itself when loaded inside another site's frame.
- **Job data is untrusted.** Titles, employers and adverts from job feeds are written into the page as text, never HTML. Links are checked to be `http(s)` before use, open in a new tab with `noopener`, and the referrer is limited to this site's origin.
- **CSV exports** escape cells that start with `=`, `+`, `-` or `@`, so a spreadsheet won't run them as formulas.
- **HTTPS everywhere.** GitHub Pages serves only over HTTPS, and the policy upgrades any `http:` request.

## The daily update

- GitHub Actions are pinned to exact commits and kept current by Dependabot.
- The workflow is read-only except for the one job that commits data.
- The Reed API key is a repository secret, passed only to the step that needs it, and is never written to the site.
- Secret scanning and push protection are on for the repository.

## Limits

GitHub Pages can't send HTTP security headers, so the policy is set with a `<meta>` tag. That covers everything except `frame-ancestors`, which is why framing is blocked in script. Browser storage is only as safe as the device and browser it's on: anyone using your browser profile can see your saved list.
