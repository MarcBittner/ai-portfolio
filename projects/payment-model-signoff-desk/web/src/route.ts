import { useEffect, useState } from 'react';

export type Route = { plan: string; page: 'board' | 'section' | 'history' | 'packages'; section: string };

export function parse(hash: string): Route {
  const [, plan = '', page = '', section = ''] = hash.replace(/^#/, '').split('/');
  if (page === 'history' || page === 'packages') return { plan, page, section: '' };
  if (page === 'section' && section) return { plan, page, section };
  return { plan, page: 'board', section: '' };
}

export const link = (plan: string, page = '', section = '') => `#/${[plan, page, section].filter(Boolean).join('/')}`;

export function useRoute(): Route {
  const [route, set] = useState(() => parse(location.hash));
  useEffect(() => {
    const read = () => set(parse(location.hash));
    addEventListener('hashchange', read);
    return () => removeEventListener('hashchange', read);
  }, []);
  return route;
}
