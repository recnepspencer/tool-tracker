import { useQuery } from '@tanstack/react-query';
import { Link, Navigate, useParams, useSearchParams } from 'react-router-dom';
import { api, result, type Model } from './client';
import { useToolCollection } from './data';
import { Button, ErrorState, LoadingState, PageHeading } from './kit';
import { useCompany } from './session';
import { normalizeUnitCode } from './unit-code';
import { UnitCodeQr } from './unit-code-qr';
import './experience/unit-codes.css';

type Asset = Model<'AssetView'>;

/** The label for a tool whose code is required, shown to managers and the holder. Other tools list theirs as a fact. */
export function UnitCodeCard({ asset }: { asset: Asset }) {
  const c = useCompany();
  if (!asset.requires_unit_code || !asset.unit_code) return null;
  return (
    <div className="unit-code-card">
      <UnitCodeQr code={asset.unit_code} className="unit-code-card__qr" />
      <div className="unit-code-card__text">
        <span>Code</span>
        <strong>{asset.unit_code}</strong>
        {c.can('tools.manage') && (
          <Link className="text-link" to={`/app/labels?tool=${asset.id}`}>
            Print label
          </Link>
        )}
      </div>
    </div>
  );
}

/** Printable labels: one tool (`?tool=`), one model's units (`?model=`), or every tool whose code is required. */
export function LabelsPage() {
  const c = useCompany();
  const [params] = useSearchParams();
  const tool = params.get('tool');
  const model = params.get('model');
  const tools = useToolCollection();
  if (!tools.data)
    return tools.isError ? (
      <ErrorState message="The tools could not be loaded." onRetry={() => void tools.refetch()} />
    ) : (
      <LoadingState label="Loading labels…" />
    );
  const labels = tools.data
    .filter(
      (item) =>
        item.requires_unit_code &&
        item.unit_code &&
        (tool ? item.id === tool : model ? item.tool_model_id === model : true),
    )
    .sort((a, b) => a.name.localeCompare(b.name) || a.unit_code!.localeCompare(b.unit_code!));
  return (
    <div className="page-content label-sheet">
      <PageHeading title="Labels" />
      <div className="label-sheet__toolbar">
        <p>
          {labels.length
            ? `${labels.length} ${labels.length === 1 ? 'label' : 'labels'}. Print on sticker paper or plain paper and tape them on.`
            : 'No tools here need a label. Labels are for models that require the code to accept.'}
        </p>
        {labels.length > 0 && <Button onClick={() => window.print()}>Print</Button>}
      </div>
      <ul className="label-sheet__grid">
        {labels.map((item) => (
          <li className="tool-label" key={item.id}>
            <UnitCodeQr code={item.unit_code!} className="tool-label__qr" />
            <div className="tool-label__text">
              <span className="tool-label__code">{item.unit_code}</span>
              <span className="tool-label__name">{item.name}</span>
              <span className="tool-label__company">{c.company_name}</span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Where a scanned label lands: the tool that carries the code. */
export function CodeLookup() {
  const c = useCompany();
  const code = normalizeUnitCode(useParams().code ?? '');
  const found = useQuery({
    queryKey: [c.company_id, 'unit-code', code],
    enabled: !!code,
    queryFn: () =>
      api
        .GET('/api/companies/{company_id}/tools', { params: { path: c.path, query: { unit_code: code, limit: 1 } } })
        .then(result),
  });
  if (found.isPending && code) return <LoadingState label="Finding this tool…" />;
  if (found.isError)
    return <ErrorState message="The tool could not be looked up." onRetry={() => void found.refetch()} />;
  const tool = found.data?.items[0];
  if (!tool)
    return <ErrorState message={`No tool in ${c.company_name} carries the code ${code || 'on this label'}.`} />;
  const field = !c.can('tools.manage') && !c.managed_warehouse_ids.length;
  const base = field ? (tool.holder_membership_id === c.membership_id ? '/app/mine' : '/app/checkout') : '/app/tools';
  return <Navigate to={`${base}/${tool.id}`} replace />;
}
