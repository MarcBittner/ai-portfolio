export const CRM_FIELDS = ['first_name', 'last_name', 'email', 'company', 'title', 'country'];

export const BUTTON_STYLES = {
  primary: { label: 'Primary (white on blue)', fg: '#ffffff', bg: '#1d4ed8' },
  dark: { label: 'Dark (white on navy)', fg: '#ffffff', bg: '#0f172a' },
  highlight: { label: 'Highlight (white on amber)', fg: '#ffffff', bg: '#f59e0b' },
};

export function seed() {
  return [
    {
      id: 'launch',
      name: 'Product launch: Edge Functions',
      published: false,
      testedOk: false,
      title: 'Edge Functions: run code close to your users',
      description: '',
      components: [
        { id: 'hero', type: 'hero', heading: 'Edge Functions is here', text: 'Deploy a function once and serve it from every region.', image: 'Region map', alt: '' },
        { id: 'code', type: 'code', heading: 'Deploy in one command', code: 'npx edge deploy ./hello.js' },
        { id: 'cta', type: 'cta', label: 'Start building', href: '#signup', style: 'highlight', event: 'cta_click' },
        {
          id: 'form', type: 'form', heading: 'Get early access', submit: 'Request access', event: '',
          fields: [
            { name: 'first', label: 'First name', crm: 'first_name' },
            { name: 'last', label: 'Last name', crm: 'last_name' },
            { name: 'email', label: 'Work email', crm: 'email' },
            { name: 'role', label: 'Job role', crm: '' },
          ],
        },
      ],
    },
    {
      id: 'webinar',
      name: 'Event: API office hours',
      published: false,
      testedOk: false,
      title: 'API office hours: live debugging with engineers',
      description: 'Join a live session on debugging API integrations, with time for your own questions at the end.',
      components: [
        { id: 'hero', type: 'hero', heading: 'API office hours', text: 'Bring a failing request. We will debug it together.', image: 'Session banner', alt: 'Banner announcing API office hours' },
        { id: 'cta', type: 'cta', label: 'Save my seat', href: '#signup', style: 'primary', event: 'cta_click' },
        {
          id: 'form', type: 'form', heading: 'Register', submit: 'Register', event: 'generate_lead',
          fields: [
            { name: 'first', label: 'First name', crm: 'first_name' },
            { name: 'email', label: 'Work email', crm: 'email' },
            { name: 'company', label: 'Company', crm: 'company' },
          ],
        },
      ],
    },
  ];
}
