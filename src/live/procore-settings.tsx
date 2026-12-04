import { formatStamp } from './format';
import { Button, ErrorState, LoadingState } from './kit';
import { useProcoreSettings, type ProcoreSettingsState } from './procore-state';
import { CommandError, CommandForm, SettingsCard } from './settings-command';
import { Field, text } from './ui';

/** Admins link the company to Procore; its active projects then arrive as jobs. */
export function ProcoreSettings() {
  const state = useProcoreSettings();
  const { enabled, connection } = state;
  if (!enabled) return null;
  return (
    <SettingsCard
      title="Procore"
      description="Keep jobs in step with your active Procore projects. Synced jobs are renamed and archived from Procore; you still choose who works on them."
      className="procore-settings"
    >
      {connection.isPending && <LoadingState label="Loading Procore connection…" />}
      {connection.isError && (
        <ErrorState message="The Procore connection could not be loaded." onRetry={() => void connection.refetch()} />
      )}
      {connection.data && <ProcoreConnection state={state} data={connection.data} />}
    </SettingsCard>
  );
}

function ProcoreConnection({
  state,
  data,
}: {
  state: ProcoreSettingsState;
  data: NonNullable<ProcoreSettingsState['connection']['data']>;
}) {
  const { sync } = state;
  const linked = data.procore_company_id !== null;
  return (
    <>
      {!data.configured && (
        <p className="settings-muted">
          Procore isn’t set up on this server yet, so nothing can sync. You can still save your company ID.
        </p>
      )}
      <CommandForm
        // A newer revision (another admin's save, or a sync) refills the field.
        key={data.revision}
        className=""
        saveWhenChanged
        label="Save company ID"
        submit={async (form) => {
          const value = text(form, 'procore_company_id');
          await state.save(value ? Number(value) : null);
        }}
      >
        <div className="settings-fields">
          <Field
            label="Procore company ID"
            name="procore_company_id"
            hint="The number after app.procore.com/ when you open your company in Procore. Leave empty to disconnect."
            defaultValue={data.procore_company_id ?? ''}
            inputMode="numeric"
            pattern="[0-9]{1,15}"
            maxLength={15}
            autoComplete="off"
          />
        </div>
      </CommandForm>
      {linked && (
        <div className="procore-status" aria-label="Procore sync status">
          <div className="admin-detail-list">
            <div>
              <strong>Last synced</strong>
              <span>{data.last_synced_at ? formatStamp(data.last_synced_at) : 'Not yet'}</span>
            </div>
            {data.last_synced_at && (
              <div>
                <strong>Last sync</strong>
                <span>{syncSummary(data)}</span>
              </div>
            )}
          </div>
          {data.last_error && (
            <p className="form-error" role="alert">
              {data.last_attempt_at ? `${formatStamp(data.last_attempt_at)}: ` : ''}
              {data.last_error}
            </p>
          )}
          <div>
            <Button variant="secondary" disabled={sync.busy || !data.configured} onClick={state.syncNow}>
              {sync.busy ? 'Syncing…' : 'Sync now'}
            </Button>
          </div>
          <CommandError error={sync.error} />
          <p className="settings-muted">Jobs also sync on their own about every 30 minutes.</p>
        </div>
      )}
    </>
  );
}

function syncSummary(data: NonNullable<ProcoreSettingsState['connection']['data']>) {
  const changes = [
    [data.created_count, 'added'],
    [data.renamed_count, 'renamed'],
    [data.archived_count, 'archived'],
    [data.restored_count, 'restored'],
  ] as const;
  const parts = changes.filter(([count]) => count > 0).map(([count, verb]) => `${count} ${verb}`);
  const projects = `${data.project_count} active ${data.project_count === 1 ? 'project' : 'projects'}`;
  return [projects, parts.length ? parts.join(', ') : 'no changes'].join(' · ');
}
