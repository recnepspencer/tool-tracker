import { useId } from 'react';
import type { Model } from './client';
import { FieldGroup, FieldShell } from './kit';
import { Field, TextArea, text } from './ui';

/** The company's own code for a unit. Left blank, a new tool gets one and an existing tool keeps its own. */
export function UnitCodeField({ code, hint }: { code?: string; hint?: string }) {
  return (
    <Field
      label="Code"
      name="unit_code"
      defaultValue={code}
      hint={hint}
      maxLength={12}
      pattern="[A-Za-z0-9][A-Za-z0-9\-]{1,11}"
      title="2 to 12 letters, numbers or dashes"
      autoCapitalize="characters"
      autoComplete="off"
      spellCheck={false}
    />
  );
}

/** Unit-level purchase and serial fields, form-owned, in the demo's field shells. Prices are US dollars. */
export function AssetDetailsFields({ asset }: { asset?: Model<'AssetView'> }) {
  const priceId = useId();
  return (
    <FieldGroup>
      {asset && <UnitCodeField code={asset.unit_code ?? ''} />}
      <Field
        label="Location in warehouse"
        name="storage_location"
        hint="optional"
        defaultValue={asset?.storage_location ?? ''}
        maxLength={80}
        placeholder="e.g. Rack 1 - A"
      />
      <Field label="Serial number" name="serial" defaultValue={asset?.serial_number ?? ''} maxLength={120} />
      <FieldShell label="Purchase price" htmlFor={priceId}>
        <div className="field-control-row field-control-row--prefixed">
          <span className="field-prefix" aria-hidden="true">
            $
          </span>
          <input
            id={priceId}
            className="field-control"
            name="price"
            type="number"
            inputMode="decimal"
            min="0"
            max="9999999999.99"
            step="0.01"
            placeholder="0.00"
            defaultValue={asset?.acquisition_cost ?? ''}
          />
        </div>
      </FieldShell>
      <Field label="Purchase date" name="purchased" type="date" defaultValue={asset?.acquisition_date ?? ''} />
      <TextArea label="Notes" name="notes" defaultValue={asset?.notes ?? ''} maxLength={4000} rows={3} />
    </FieldGroup>
  );
}

export function assetDetailsInput(form: FormData) {
  return {
    unit_code: text(form, 'unit_code').toUpperCase() || null,
    serial_number: text(form, 'serial') || null,
    acquisition_cost: text(form, 'price') || null,
    acquisition_date: text(form, 'purchased') || null,
    notes: text(form, 'notes'),
    storage_location: text(form, 'storage_location'),
  };
}

export function purchasePrice(asset: Model<'AssetView'>) {
  return asset.acquisition_cost === null
    ? 'Not recorded'
    : new Intl.NumberFormat(undefined, {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(Number(asset.acquisition_cost));
}
