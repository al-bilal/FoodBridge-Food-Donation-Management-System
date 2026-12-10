import type { Role } from '../api/types';

export const homeFor: Record<Role, string> = {
  donor: '/donor',
  charity: '/charity',
  administrator: '/admin',
};

/** Only follow "return to" paths that belong to the user's own area. */
export function safeReturnPath(path: string | undefined, role: Role): string {
  const home = homeFor[role];
  if (path && (path === '/account' || path === home || path.startsWith(`${home}/`))) return path;
  return home;
}
