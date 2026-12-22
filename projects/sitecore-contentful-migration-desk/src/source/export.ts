import type { SitecoreItem, SitecoreTemplate } from '../shared/types.js';

const id = (n: number) => `{6F1A2C40-0000-4000-8000-${String(n).padStart(12, '0')}}`;

export const templates: SitecoreTemplate[] = [
  {
    name: 'Article Page',
    fields: [
      { name: 'Page Title', type: 'Single-Line Text', required: true },
      { name: 'Summary', type: 'Single-Line Text', required: true },
      { name: 'Body', type: 'Rich Text', required: true },
      { name: 'Published', type: 'Date', shared: true },
      { name: 'Related Pages', type: 'Multilist', shared: true },
    ],
  },
  {
    name: 'Hero',
    fields: [
      { name: 'Heading', type: 'Single-Line Text', required: true },
      { name: 'Picture', type: 'Image', required: true, shared: true },
      { name: 'Call To Action', type: 'General Link' },
    ],
  },
  {
    name: 'Promo Card',
    fields: [
      { name: 'Title', type: 'Single-Line Text', required: true },
      { name: 'Text', type: 'Rich Text' },
      { name: 'Link', type: 'General Link', required: true },
      { name: 'Theme', type: 'Droplist', shared: true },
    ],
  },
];

export const ids = {
  claims: id(1),
  winter: id(2),
  contact: id(3),
  claimsHero: id(11),
  winterHero: id(12),
  claimsPromo: id(21),
  winterPromo: id(22),
  retired: id(99),
};

export const items: SitecoreItem[] = [
  {
    id: ids.claims,
    path: '/sitecore/content/Site/Home/Claims guide',
    template: 'Article Page',
    versions: {
      'en-US': {
        'Page Title': 'How to make a travel claim',
        Summary: 'What to collect, when to send it and how long it takes.',
        Body: `<h2>Before you start</h2><p>Keep <strong>every receipt</strong> and a note of the date.</p><ul><li>Booking reference</li><li>Police or carrier report</li></ul><h2>Send it</h2><p>Send the form within 28 days. <a href="~/link.aspx?_id=${ids.contact}">Contact the claims team</a> if you are still abroad.</p><p><font color="red">We reply within 5 working days.</font></p>`,
        Published: '20260114T000000Z',
        'Related Pages': [ids.winter, ids.contact],
      },
      'fr-FR': {
        'Page Title': 'Comment déclarer un sinistre voyage',
        Summary: 'Les pièces à réunir, les délais et la durée du traitement.',
        Body: `<h2>Avant de commencer</h2><p>Gardez <strong>chaque reçu</strong> et notez la date.</p><ul><li>Référence de réservation</li><li>Déclaration de police ou du transporteur</li></ul><h2>Envoi</h2><p>Envoyez le formulaire sous 28 jours. <a href="~/link.aspx?_id=${ids.contact}">Contactez le service sinistres</a> si vous êtes encore à l'étranger.</p>`,
      },
    },
    renderings: [
      { placeholder: 'main-hero', component: 'HeroBanner', datasource: ids.claimsHero },
      { placeholder: 'main-aside', component: 'PromoCard', datasource: ids.claimsPromo },
    ],
  },
  {
    id: ids.winter,
    path: '/sitecore/content/Site/Home/Winter sports cover',
    template: 'Article Page',
    versions: {
      'en-US': {
        'Page Title': 'Winter sports cover',
        Summary: 'Skiing and snowboarding, on and off marked runs.',
        Body: `<h2>What is covered</h2><p>Lift pass, hired equipment and rescue from the slope.</p><h3>Off piste</h3><p>Covered with a qualified guide. See the <a href="~/link.aspx?_id=${ids.retired}">2024 resort list</a>.</p>`,
        Published: '20251102T000000Z',
        'Related Pages': [ids.claims],
      },
    },
    renderings: [
      { placeholder: 'main-hero', component: 'HeroBanner', datasource: ids.winterHero },
      { placeholder: 'main-aside', component: 'PromoCard', datasource: ids.winterPromo },
    ],
  },
  {
    id: ids.contact,
    path: '/sitecore/content/Site/Home/Contact claims',
    template: 'Article Page',
    versions: {
      'en-US': {
        'Page Title': 'Contact the claims team',
        Summary: 'Phone lines are open every day.',
        Body: '<h2>Abroad</h2><p>Call the number on your policy. Read <a href="https://www.gov.uk/foreign-travel-advice">official travel advice</a> before you move on.</p>',
        Published: '20251020T000000Z',
        'Related Pages': [ids.claims],
      },
      'fr-FR': {
        'Page Title': 'Contacter le service sinistres',
        Summary: 'Les lignes sont ouvertes tous les jours.',
        Body: '<h2>À l\'étranger</h2><p>Appelez le numéro indiqué sur votre contrat.</p>',
      },
    },
  },
  {
    id: ids.claimsHero,
    path: '/sitecore/content/Site/Data/Heroes/Claims',
    template: 'Hero',
    versions: {
      'en-US': {
        Heading: 'Claim in three steps',
        Picture: { mediaId: id(31), file: 'claims-desk.svg', alt: 'A traveller filling in a claim form' },
        'Call To Action': { text: 'Start a claim', linktype: 'internal', id: ids.contact },
      },
      'fr-FR': {
        Heading: 'Déclarez en trois étapes',
        'Call To Action': { text: 'Déclarer', linktype: 'internal', id: ids.contact },
      },
    },
  },
  {
    id: ids.winterHero,
    path: '/sitecore/content/Site/Data/Heroes/Winter',
    template: 'Hero',
    versions: {
      'en-US': {
        Heading: 'Cover that goes up the mountain',
        Picture: { mediaId: id(32), file: 'ski-slope.svg', alt: '' },
        'Call To Action': { text: 'Get a quote', linktype: 'external', url: 'https://quote.example.com/winter' },
      },
    },
  },
  {
    id: ids.claimsPromo,
    path: '/sitecore/content/Site/Data/Promos/Claim tracker',
    template: 'Promo Card',
    versions: {
      'en-US': {
        Title: 'Track an open claim',
        Text: '<p>See where your claim is <em>without phoning</em>.</p>',
        Link: { text: 'Open the tracker', linktype: 'external', url: 'https://claims.example.com/track' },
        Theme: 'navy',
      },
    },
  },
  {
    id: ids.winterPromo,
    path: '/sitecore/content/Site/Data/Promos/Claims help',
    template: 'Promo Card',
    versions: {
      'en-US': {
        Title: 'Hurt on the slope?',
        Text: '<p>Rescue costs are claimed like any other expense.</p>',
        Link: { text: 'How to claim', linktype: 'internal', id: ids.claims },
        Theme: 'ice',
      },
    },
  },
];
