# Invoice Agent — public site (GitHub Pages)

Static pages for **WhatsApp / Meta business verification**: home, privacy policy, terms, contact.

## Before you publish

1. Search in `docs/*.html` for `[Your Legal Business Name]`, `[privacy@yourdomain.com]`, `[Month Day, Year]`, etc., and replace with your real details.
2. Commit the `docs/` folder to your GitHub repository.

## Enable GitHub Pages

1. On GitHub: **Settings → Pages**.
2. **Build and deployment → Source**: *Deploy from a branch*.
3. **Branch**: `main` (or your default), folder **`/docs`**, Save.

Your site URL will be:

`https://<your-username>.github.io/invoice-agent/`

(Replace `invoice-agent` if the repository name differs.)

## Use in Meta Business Suite

- **Business website**: `https://<username>.github.io/invoice-agent/`
- **Privacy policy URL**: `https://<username>.github.io/invoice-agent/privacy-policy.html`

## Optional: custom domain

Add a `CNAME` file in `docs/` containing your domain (e.g. `www.yourbusiness.com`), configure DNS at your registrar, and set the custom domain under Pages settings.
