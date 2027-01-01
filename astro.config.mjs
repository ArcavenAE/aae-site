// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

// The public address. It sets canonical links and the sitemap; wrangler.jsonc
// attaches the same hostname.
export default defineConfig({
  site: 'https://docs.darkatelier.org',
  integrations: [
    starlight({
      title: 'DARKATELIER',
      description: 'Guides and references for the ArcavenAE projects.',
      favicon: '/favicon.svg',
      customCss: ['./src/styles/aae.css'],
      // Dark only: set the stored choice and the attribute before first paint.
      head: [
        {
          tag: 'script',
          content:
            "try{localStorage.setItem('starlight-theme','dark')}catch(e){}document.documentElement.dataset.theme='dark';",
        },
      ],
      components: {
        ThemeSelect: './src/components/NoThemeSelect.astro',
        Footer: './src/components/Footer.astro',
      },
      sidebar: [
        { slug: 'one-screen' },
        ...(process.env.PUBLIC_DOOR_TWO === 'on' ? [{ slug: 'keep-working' }] : []),
        { slug: 'what-else' },
        { label: 'Start here', items: [{ slug: 'e1-tour' }, { slug: 'm3-tour' }, { slug: 'c3-tour' }, { slug: 'c1-tour' }, { slug: 'e2-tour' }, { slug: 'about' }] },
        { label: 'Stories', items: [{ slug: 'handoff' }, { slug: 'budgets' }, { slug: 'fleet-view' }, { slug: 'harnesses' }] },
        {
          label: 'Use cases',
          items: [
            { slug: 'recover-a-lost-fleet' },
            { slug: 'permissions-follow-the-manifest' },
            { slug: 'keep-a-team-running-while-away' },
            { slug: 'agents-ask-instead-of-stalling' },
            { slug: 'first-run' },
            { slug: 'honest-limits-max-age-handoff' },
            { slug: 'a-manifest-refused-before-anything-starts' },
            { slug: 'rotate-before-the-context-fills' },
            { slug: 'a-supervisor-over-teams' },
            { slug: 'a-review-team' },
          ],
        },
        {
          label: 'director',
          items: [
            { slug: 'director-shim' },
            { slug: 'real-failures-and-fixes' },
            { slug: 'what-is-blocked-on-me' },
            { slug: 'the-ask-that-outlived-its-session' },
            { slug: 'who-is-waiting-on-whom' },
            { slug: 'relay-without-borrowed-authority' },
            { slug: 'two-seats-on-one-bus' },
            { slug: 'a-mixed-fleet-degraded-per-capability' },
          ],
        },
        { label: 'marvel command reference', items: [{ autogenerate: { directory: 'reference' } }] },
      ],
    }),
  ],
});
