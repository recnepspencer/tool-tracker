import { useQuery } from '@tanstack/react-query';
import { api, result } from './client';
import { useCompany } from './session';
import { useCommand } from './settings-command-state';

/** The company's Procore link and last sync, for admins only. */
export function useProcoreSettings() {
  const c = useCompany();
  const enabled = c.can('company.manage');
  const connection = useQuery({
    queryKey: [c.company_id, 'procore'],
    queryFn: () => api.GET('/api/companies/{company_id}/procore', { params: { path: c.path } }).then(result),
    enabled,
  });
  const sync = useCommand();
  return {
    c,
    enabled,
    connection,
    sync,
    save: (procoreCompanyId: number | null) => {
      const revision = connection.data?.revision ?? 1;
      return api
        .POST('/api/companies/{company_id}/procore', {
          params: { path: c.path },
          body: { expected_revision: revision, procore_company_id: procoreCompanyId },
        })
        .then(result);
    },
    syncNow: () =>
      void sync.run(() =>
        api.POST('/api/companies/{company_id}/procore/sync', { params: { path: c.path } }).then(result),
      ),
  };
}
export type ProcoreSettingsState = ReturnType<typeof useProcoreSettings>;
