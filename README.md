# aae-site

A reader who wants to learn the ArcavenAE projects has to hunt through each repository's README to find guides and references. This repository is the documentation site that gathers them in one place.

Status: first slice. It is an [Astro Starlight](https://starlight.astro.build) site with one step-through page, the generated marvel command reference, and `llms.txt`. More projects land by PR.

## Layout

- `src/content/docs/`: the pages. `e1-tour.md` is the step-through; `reference/` is generated.
- `public/llms.txt`: a plain list of the pages for tools and agents. Generated with the reference.
- `reference-source.txt`: the marvel commit the reference was copied from.
- `scripts/sync-marvel-reference.py`: copies marvel's `docs/reference/` into `src/content/docs/reference/`, adds the front matter Starlight needs, and rewrites `llms.txt`.

## Refresh the reference

```sh
python3 scripts/sync-marvel-reference.py <path-to-marvel-checkout>
```

Run it against a marvel checkout at the commit you want, then commit the result. The script uses only the standard library.

## Build

The site builds in CI (`.github/workflows/site.yml`) on every pull request and on main. The build checks internal links and dry-runs the deploy without a token. Do not run `npm` on a fleet host; build on a machine that is not part of the agent fleet, or read the CI result. CI installs from the committed `package-lock.json` with `npm ci`, so a dependency change needs a matching lockfile made off the fleet. Both jobs block outbound traffic except the hosts the workflow lists, so a new host needs a change there.

## Deploy

The same workflow publishes the built site to <https://docs.darkatelier.org> as a Cloudflare Worker named `aae-site` (`wrangler.jsonc`): the built pages are static assets, and a script (`worker/index.js`) with an R2 binding named `MEDIA` serves `/media/` from the bucket and hands every other path to the assets. The deploy job runs only from main, on a push or a manual run, and only while the repository variable `CF_READY` is `true`. It uses the `production` environment, the secret `CLOUDFLARE_API_TOKEN` and the variables `CLOUDFLARE_ACCOUNT_ID` and `R2_BUCKET`. Before wrangler runs, the job fails unless `bucket_name` in `wrangler.jsonc` equals `R2_BUCKET`, so the Worker cannot deploy bound to another bucket. It is not verified which permissions `CLOUDFLARE_API_TOKEN` carries, or whether a deploy with an R2 binding needs an R2 permission on it; if the first deploy fails at wrangler, check the token first. The build job packs its installed `node_modules` for it, so the deploy job installs nothing. The `wrangler` version in `package.json` and `wranglerVersion` in the workflow must match.

## Media

Rendered tape media stays out of git. The Worker serves it from the bucket at `/media/`, read only (GET and HEAD, with ranges and conditional requests). `marvel` attaches each tape's `.mp4` and `.gif` to a release, and `.github/workflows/media.yml` copies them into the R2 bucket under `media/marvel/<tag>/`. Start it by hand on main with the release tag (Actions, "Media", Run workflow). It runs only while `CF_READY` is `true`, uses the `production` environment, the secrets `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY` and the variables `R2_BUCKET` and `CLOUDFLARE_ACCOUNT_ID`. It never overwrites an object: a repeat run passes on files already there with the same content and fails on any that differ.

The upload logic is `scripts/media.sh`. Its tests use stand-ins for `gh` and `aws`, need the Python standard library and `yq`, and run in the build job:

```sh
python3 -m unittest discover -s tests -v
```

A hand recording of signed-in agents cannot be rendered by a release or by CI, so it is committed under `public/recordings/` and served as a plain asset. `/one-screen/` has one.

## Not here yet

Pull request previews are not set up.

## Theme

The look is dark only (the theme picker is removed and `astro.config.mjs` forces the dark attribute). Tokens and the type rules are in `src/styles/aae.css`. The favicon, `public/favicon.svg`, is a plain SVG monogram; no logo PNG is stored or served here. The wordmark face is Montserrat 500, fetched by the CI build from a pinned URL into `public/fonts/` together with its OFL license text, and checked against a pinned sha256. The files are not committed. The wordmark falls back to the system sans stack only if the font file is missing.
