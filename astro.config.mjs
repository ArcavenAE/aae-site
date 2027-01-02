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
        { slug: 'what-else', label: 'Browse every use case' },
        ...(process.env.PUBLIC_DOOR_TWO === 'on' ? [{ slug: 'keep-working' }] : []),
        // The three ideas of the front page. Every guide is in exactly one of them.
        {
          label: 'See and move between your agents',
          items: [
            { slug: 'one-screen' },
            { slug: 'e1-tour' },
            { slug: 'm3-tour' },
            { slug: 'fleet-view' },
            { slug: 'keep-a-team-running-while-away' },
            { slug: 'e2-tour' },
            { slug: 'recover-a-lost-fleet' },
            { slug: 'what-is-blocked-on-me' },
            { slug: 'who-is-waiting-on-whom' },
            { slug: 'the-ask-that-outlived-its-session' },
          ],
        },
        {
          label: 'Run different agents together',
          items: [
            { slug: 'harnesses' },
            { slug: 'budgets' },
            { slug: 'handoff' },
            { slug: 'rotate-before-the-context-fills' },
            { slug: 'honest-limits-max-age-handoff' },
            { slug: 'a-review-team' },
            { slug: 'a-supervisor-over-teams' },
            { slug: 'c1-tour' },
            { slug: 'agents-ask-instead-of-stalling' },
            { slug: 'two-seats-on-one-bus' },
            { slug: 'relay-without-borrowed-authority' },
            { slug: 'a-mixed-fleet-degraded-per-capability' },
            { slug: 'real-failures-and-fixes' },
          ],
        },
        {
          label: 'Use your own tools',
          items: [
            { slug: 'first-run' },
            { slug: 'c3-tour' },
            { slug: 'a-manifest-refused-before-anything-starts' },
            { slug: 'permissions-follow-the-manifest' },
            { slug: 'director-shim' },
          ],
        },
        { label: 'marvel command reference', items: [{ autogenerate: { directory: 'reference' } }] },
        { slug: 'about' },
      ],
    }),
  ],
});
