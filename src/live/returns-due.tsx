import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { api, errorMessage, result, type Model } from './client';
import { calendarDate } from './format';
import { Button } from './kit';
import { QueueSection } from './queue-list';
import { useCompany } from './session';

type Extension = Model<'ExtensionRequest'>;

/**
 * Tools past the date their holder said they'd bring them back, and holders asking for more time,
 * for the warehouses the viewer manages. Shown on the Queue only when there is something.
 */
export function ReturnsDue() {
  const c = useCompany();
  const cache = useQueryClient();
  const query = useQuery({
    queryKey: [c.company_id, 'returns-due'],
    queryFn: () => api.GET('/api/companies/{company_id}/returns-due', { params: { path: c.path } }).then(result),
  });
  const decide = useMutation({
    mutationFn: ({ item, action }: { item: Extension; action: 'approve' | 'decline' }) =>
      api
        .POST('/api/companies/{company_id}/extensions/{extension_id}/{action}', {
          params: { path: { ...c.path, extension_id: item.id, action } },
          body: { expected_revision: item.revision, note: '' },
        })
        .then(result),
    onSettled: () => cache.invalidateQueries({ queryKey: [c.company_id] }),
  });
  const data = query.data;
  if (!data || (!data.overdue.length && !data.extensions.length)) return null;
  return (
    <>
      {data.extensions.length > 0 && (
        <QueueSection title="Asking for more time" count={data.extensions.length}>
          {data.extensions.map((item) => (
            <li key={item.id} className="queue-row returns-row">
              <Link className="returns-row__text" to={`/app/tools/${item.asset_id}`}>
                <strong>
                  {item.requested_by_name} wants to keep the {item.name} until {calendarDate(item.requested_until)}
                </strong>
                {item.note && <span className="queue-row__note">“{item.note}”</span>}
                <span className="queue-row__meta">
                  {item.unit_code} · {item.due_on ? `due ${calendarDate(item.due_on)}` : 'no due date'}
                </span>
              </Link>
              <div className="queue-row__actions">
                <Button
                  variant="secondary"
                  disabled={decide.isPending}
                  aria-label={`Decline more time for ${item.name}`}
                  onClick={() => decide.mutate({ item, action: 'decline' })}
                >
                  Decline
                </Button>
                <Button
                  disabled={decide.isPending}
                  aria-label={`Approve more time for ${item.name}`}
                  onClick={() => decide.mutate({ item, action: 'approve' })}
                >
                  Approve
                </Button>
              </div>
            </li>
          ))}
        </QueueSection>
      )}
      {decide.error && (
        <p className="form-error" role="alert">
          {errorMessage(decide.error)}
        </p>
      )}
      {data.overdue.length > 0 && (
        <QueueSection title="Overdue" count={data.overdue.length}>
          {data.overdue.map((item) => (
            <li key={item.asset_id} className="queue-row returns-row">
              <Link className="returns-row__text" to={`/app/tools/${item.asset_id}`}>
                <strong>
                  {item.holder_name} has the {item.name}
                </strong>
                <span className="queue-row__meta returns-row__late">
                  {item.unit_code} · due {calendarDate(item.due_on)} · {item.days_overdue}{' '}
                  {item.days_overdue === 1 ? 'day' : 'days'} late
                </span>
              </Link>
            </li>
          ))}
        </QueueSection>
      )}
    </>
  );
}
