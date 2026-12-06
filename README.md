# adrianionescu.eu

Personal website of Adrian Ionescu: advisory profile and policy analysis.

## Editing content
Use **Pages CMS** at https://app.pagescms.org (sign in with GitHub, open this repository).

- **Analyses**: one entry per analysis. Saving publishes it on the Analysis page in English and Romanian.
- **Home page**: all home page text, both languages.
- **Uploads**: images, PDFs and data files used by analyses.

Each save is a commit; the *Build and deploy* workflow regenerates and publishes the site in about a minute.

## How it is built
- `content/home.yml`, `content/analyses/*.yml`: editable content
- `build/build.py`: generates the home, analysis index and analysis pages into `_site/`
- `assets/`, `apl-reforma/`, `romania-reforma/`, `uploads/`: copied unchanged
- `.github/workflows/deploy.yml`: runs the build and publishes to GitHub Pages
- Root `index.html`, `ro/`, `analysis/` in the repository are not used: those pages are always regenerated from `content/`.

Text and data: CC BY 4.0 unless stated otherwise.
