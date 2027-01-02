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
            { slug: 'one-screen', label: 'See every agent on one screen' },
            { slug: 'e1-tour', label: 'Marvel in two minutes' },
            { slug: 'm3-tour', label: "Read and type into an agent's window" },
            { slug: 'fleet-view', label: 'See the agents on all your machines in one list' },
            { slug: 'keep-a-team-running-while-away', label: 'Keep a team running while you are away' },
            { slug: 'e2-tour', label: 'Replace an agent that was killed' },
            { slug: 'recover-a-lost-fleet', label: 'Recover an agent that died while nobody watched' },
            { slug: 'what-is-blocked-on-me', label: 'See what is blocked on you' },
            { slug: 'who-is-waiting-on-whom', label: 'See who is waiting on whom' },
            { slug: 'the-ask-that-outlived-its-session', label: 'Find a question after the agent that asked it has stopped' },
          ],
        },
        {
          label: 'Run different agents together',
          items: [
            { slug: 'harnesses', label: 'Claude Code, Codex and opencode in one team' },
            { slug: 'budgets', label: 'See what your agents spend, and cap it' },
            { slug: 'handoff', label: 'Hand off to a fresh agent' },
            { slug: 'rotate-before-the-context-fills', label: 'Change agents before the context fills' },
            { slug: 'honest-limits-max-age-handoff', label: 'Where replacing an agent by age falls short' },
            { slug: 'a-review-team', label: 'A review team in one file' },
            { slug: 'a-supervisor-over-teams', label: 'A supervisor over several teams' },
            { slug: 'c1-tour', label: 'Ask an agent a question and read the answer' },
            { slug: 'agents-ask-instead-of-stalling', label: 'Agents that ask instead of stalling' },
            { slug: 'two-seats-on-one-bus', label: 'Connect a first pair of agents' },
            { slug: 'relay-without-borrowed-authority', label: 'A message that is refused, and the record it leaves' },
            { slug: 'a-mixed-fleet-degraded-per-capability', label: "Notice an agent that can't get its mail" },
            { slug: 'real-failures-and-fixes', label: 'Real failures of the message service' },
          ],
        },
        {
          label: 'Use your own tools',
          items: [
            { slug: 'first-run', label: 'First run, from install to a running team' },
            { slug: 'c3-tour', label: 'Keep a Mac awake with a program Marvel runs' },
            { slug: 'a-manifest-refused-before-anything-starts', label: 'A missing tool is named before anything starts' },
            { slug: 'permissions-follow-the-manifest', label: 'Change what an agent is allowed to do' },
            { slug: 'director-shim', label: 'Connect your own agent to the message service' },
          ],
        },
        { label: 'marvel command reference', items: [{ autogenerate: { directory: 'reference' } }] },
        { slug: 'about' },
      ],
    }),
  ],
});
