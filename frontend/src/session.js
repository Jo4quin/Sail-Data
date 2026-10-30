import { validateSession } from './domain.js';

/** A failed real-data connection must never quietly become a synthetic session. */
export async function loadConnectedSession(fetcher = fetch) {
  const response = await fetcher('./api/session', { cache: 'no-store' });
  if (response.status === 404) throw new Error('Todavía no hay una regata real conectada. Prepará los datos con npm run connect y reiniciá el servidor.');
  if (!response.ok) throw new Error('No se pudo leer la sesión local. Revisá el servidor y volvé a intentar.');
  const session = validateSession(await response.json());
  if (session.races.some(r => r.source.kind !== 'local')) throw new Error('La conexión local debe contener datos reales. La demo se abre por separado.');
  return session;
}
