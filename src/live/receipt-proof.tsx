import { useId, useRef, useState } from 'react';
import { Camera, Check, ScanLine, X } from 'lucide-react';
import { CodeScanner } from './code-scanner';
import { TextField } from './kit';
import { checkPhoto, photoTypes, uploadPhoto } from './photos';
import { normalizeUnitCode } from './unit-code';
import './experience/unit-codes.css';

/**
 * What a receiver offers to prove which unit arrived: the code on its label,
 * scanned or typed, or a photo that shows the code for a manager to check.
 */
export function useReceiptProof(companyId: string) {
  const [code, setCode] = useState('');
  const [scanned, setScanned] = useState(false);
  const [photo, setPhoto] = useState<File | null>(null);
  // A failed accept leaves the upload staged; the retry sends the same file id.
  const staged = useRef<{ file: File; id: string } | null>(null);
  return {
    code,
    scanned,
    photo,
    ready: normalizeUnitCode(code).length >= 2 || !!photo,
    setCode: (value: string) => {
      setScanned(false);
      setCode(value.toUpperCase());
    },
    setScannedCode: (value: string) => {
      setScanned(true);
      setCode(value);
    },
    setPhoto: (file: File | null) => {
      if (file) checkPhoto(file);
      setPhoto(file);
    },
    /** The proof fields of the accept command, uploading the photo when that is the proof. */
    async body(): Promise<{ unit_code?: string; photo_id?: string }> {
      const typed = normalizeUnitCode(code);
      if (typed) return { unit_code: typed };
      if (!photo) throw new Error('Scan or type the code on this tool, or attach a photo that shows it.');
      if (staged.current?.file !== photo) {
        const form = new FormData();
        form.set('photo', photo);
        const id = await uploadPhoto(companyId, form, 'handoff');
        if (!id) throw new Error('That photo could not be read. Take it again.');
        staged.current = { file: photo, id };
      }
      return { photo_id: staged.current.id };
    },
  };
}
export type ReceiptProof = ReturnType<typeof useReceiptProof>;

/** Scan, type or photograph the code on a tool before taking custody of it. */
export function ReceiptProofFields({ proof, disabled = false }: { proof: ReceiptProof; disabled?: boolean }) {
  const photoId = useId();
  const [scanning, setScanning] = useState(false);
  const [photoError, setPhotoError] = useState('');
  const typed = normalizeUnitCode(proof.code);
  const scanned = proof.scanned && !!typed;
  return (
    <div className="receipt-proof">
      <div className="receipt-proof__lead">
        <strong>Confirm the code on this tool</strong>
        <span>Scan its label or type the code. If you can’t, take a photo that shows the code.</span>
      </div>
      <div className="receipt-proof__code">
        <TextField
          label="Code on the tool"
          value={proof.code}
          onChange={proof.setCode}
          disabled={disabled}
          maxLength={12}
          autoCapitalize="characters"
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          placeholder="e.g. F8NE"
        />
        <button type="button" className="receipt-proof__scan" disabled={disabled} onClick={() => setScanning(true)}>
          {scanned ? <Check aria-hidden="true" /> : <ScanLine aria-hidden="true" />}
          {scanned ? 'Scanned' : 'Scan label'}
        </button>
      </div>
      {!typed && (
        <div className={proof.photo ? 'custody-photo-picker custody-photo-picker--selected' : 'custody-photo-picker'}>
          <input
            id={photoId}
            className="visually-hidden"
            type="file"
            accept={photoTypes.join(',')}
            capture="environment"
            disabled={disabled}
            onChange={(event) => {
              setPhotoError('');
              try {
                proof.setPhoto(event.target.files?.[0] ?? null);
              } catch (failure) {
                event.target.value = '';
                setPhotoError(failure instanceof Error ? failure.message : 'Choose a different photo.');
              }
            }}
          />
          <label className="custody-photo-picker__select" htmlFor={photoId}>
            <span className="custody-photo-picker__icon" aria-hidden="true">
              {proof.photo ? <Check /> : <Camera />}
            </span>
            <span>
              <strong>{proof.photo ? 'Photo attached' : 'Photo of the code'}</strong>
              <small>{proof.photo?.name ?? 'The code must be readable in the photo'}</small>
            </span>
          </label>
          {proof.photo && (
            <button
              type="button"
              className="custody-photo-picker__remove"
              aria-label="Remove attached photo"
              onClick={() => proof.setPhoto(null)}
            >
              <X />
            </button>
          )}
        </div>
      )}
      {photoError && (
        <small className="pending-handoff-error" role="alert">
          {photoError}
        </small>
      )}
      {proof.photo && !typed && (
        <small className="receipt-proof__note">A manager will check this photo against the tool’s code.</small>
      )}
      {scanning && (
        <CodeScanner
          onClose={() => setScanning(false)}
          onCode={(code) => {
            proof.setScannedCode(code);
            setScanning(false);
          }}
        />
      )}
    </div>
  );
}

/** A coded tool is asked for by the code on its label, so the worker gets that exact unit. */
export function RequestCodeField() {
  const [code, setCode] = useState('');
  const [scanning, setScanning] = useState(false);
  return (
    <div className="receipt-proof detail-action-field">
      <div className="receipt-proof__lead">
        <strong>Enter this tool’s code</strong>
        <span>It’s on the tool’s label, and it tells the warehouse exactly which one you want.</span>
      </div>
      <div className="receipt-proof__code">
        <TextField
          label="Code on the tool"
          name="unit_code"
          value={code}
          onChange={(value) => setCode(value.toUpperCase())}
          required
          maxLength={12}
          autoCapitalize="characters"
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          placeholder="e.g. F8NE"
        />
        <button type="button" className="receipt-proof__scan" onClick={() => setScanning(true)}>
          <ScanLine aria-hidden="true" />
          Scan label
        </button>
      </div>
      {scanning && (
        <CodeScanner
          onClose={() => setScanning(false)}
          onCode={(value) => {
            setCode(value);
            setScanning(false);
          }}
        />
      )}
    </div>
  );
}
