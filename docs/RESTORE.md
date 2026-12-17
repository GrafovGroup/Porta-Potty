# Restore, edit and verify

The recovery kit supports CPython 3.9 or newer with its standard library. The original Next.js server, package registry, deployment provider and internet are unnecessary after download. Use a folder with several gigabytes free. All example paths below start in a **new** location. Builders refuse to overwrite an existing export or project.

## Start from GitHub

```sh
git clone https://github.com/GrafovGroup/Porta-Potty.git
cd Porta-Potty
git rev-parse HEAD
python3 tools/verify.py
python3 recovery/rebuild.py editable
python3 editable/project.py build
python3 recovery/check.py editable/dist
python3 editable/project.py serve
```

For the exact preservation snapshot use the commit recorded with your backup. In a fresh clone, run `git switch --detach COMMIT` with that hash before verification. The repository has ordinary files with no Git LFS objects or submodules. Keep the root checksums with your copy.

Open [English](http://127.0.0.1:8796/), [French](http://127.0.0.1:8796/fr), [a local service page](http://127.0.0.1:8796/locations/toronto/standard-portable-toilet-rental), [a French service page](http://127.0.0.1:8796/fr/emplacements/toronto/location-standard-portable-toilet), [quote preview](http://127.0.0.1:8796/contact) or [calculator embed](http://127.0.0.1:8796/embed/calculator?lang=fr). Stop with Ctrl+C. For a different port use `python3 editable/project.py serve --port 8877` and change the address accordingly. Paths start at the web root. Opening an exported page with file:// will break resources.

## Start from the private ZIP

1. Keep the original ZIP and its adjacent .sha256 file together. Compare `shasum -a 256 YOUR-FILE.zip` with the separately recorded SHA-256 before extraction, or run `shasum -a 256 -c YOUR-FILE.zip.sha256` in their parent folder. On Windows use `Get-FileHash -Algorithm SHA256`.
2. Use a standard ZIP extractor in an empty directory, including dotfiles. Keep permissions private. From its root run `shasum -a 256 -c PACKAGE-SHA256.txt`. This checks the full package, including private documents and ready-to-edit material. Verify before changing any files.
3. Read START-HERE.md. The `repository/` directory contains the verified publication snapshot. The sibling `editable/` already contains an independent project and its `dist/` export. Run `python3 editable/project.py serve` from the package root to open that export.
4. Prove a fresh rebuild in the extracted folder with the following commands. Both target directories must be new.

```sh
cd repository
python3 tools/verify.py
python3 recovery/rebuild.py ../new-project
python3 ../new-project/project.py build ../new-export
python3 recovery/check.py ../new-export
python3 ../new-project/project.py serve ../new-export
```

Keep private notes, the package and the whole archive outside any document root. The ZIP is private because of its contents and location. It has no password encryption. Keep a separately secured second copy off the original machine.

## Edit a copy

The generated project contains its own [editing guide](../recovery/PROJECT.md.in). Use `pages/<path>/body.html` for page copy, `head.html` for metadata and JSON-LD, `page.json` for bindings, `templates/` for shared HTML and `public/` for graphics, interface CSS and controls. The homepage files sit directly under `pages/`. Changes to the archival CSV or JSON extracts do not automatically update HTML. Keep edits in the generated project, under your own version control. Never regenerate over your work.

For a quick build and preview after editing, run `python3 project.py preview` inside the editable folder. To save another static release, use `python3 project.py build dist-02` followed by `python3 project.py serve dist-02`. Use the capture comparison before intentional edits. It is designed to flag later content differences.

For a repeatable comparison against the original verified export, use the [file-level export manifest](export.sha256). From a fresh export directory run `shasum -a 256 -c /absolute/path/to/docs/export.sha256`. The [verification notes](VERIFICATION.md) explain the other checks.

## Prepare a public launch separately

* Host the export alone. Configure extensionless routes, correct MIME types, MP4 range requests and error status handling. Serve path directories as index.html without adding a slash. Match the 308 slash policy, preserving query parameters. Map the French calculator query before resolving the index file. Retain working legacy aliases unless the migration review directs otherwise.
* Configure valid certificates for apex and www and enforce HTTPS with redirects to the apex. Retain path, query and language. Review [the migration worksheet](migration.csv), [source status map](url-map.csv) and [SEO audit](SEO-AEO.md). Keep staging out of search. The Python preview adds an explicit noindex header to all responses. Use production indexing rules only after review.
* Preserve or update canonical, social, hreflang, schema, embed example and sitemap URLs together. If changing imagery, update all sizes and related metadata. Maintain existing noindex directives until an intentional SEO decision is made.
* Restore real quote delivery, consent, monitoring and other services separately. The preview intentionally blocks server submissions and tracking. Do not rely on a visible success message, quote estimate or public email address as evidence of delivery. Test replacement workflows in a controlled environment. Review [deletion readiness](DELETION.md) before cancellation.
