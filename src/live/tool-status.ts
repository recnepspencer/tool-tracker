import type { Model } from './client';
import type { StatusTone } from './kit';

type Asset = Pick<Model<'AssetView'>, 'lifecycle' | 'missing' | 'serviceability' | 'holder_membership_id'> &
  Partial<Pick<Model<'AssetView'>, 'requested_by_name' | 'overdue'>>;

/**
 * The demo's single tool status. Lifecycle wins, then loss, then condition,
 * then custody, so a damaged tool someone is holding still reads as damaged.
 */
export function toolStatus(asset: Asset): StatusTone {
  if (asset.lifecycle !== 'active') return 'retired';
  if (asset.missing) return 'lost';
  if (asset.serviceability !== 'serviceable') return 'damaged';
  // Past the date its holder said they'd bring it back.
  if (asset.holder_membership_id) return asset.overdue ? 'overdue' : 'checked-out';
  // Someone has asked for it; it isn't free to take until that request is decided.
  return asset.requested_by_name ? 'requested' : 'in-stock';
}

/** Badge copy used in the control room and the tool sheet. */
export const statusLabel: Record<StatusTone, string> = {
  'in-stock': 'In stock',
  requested: 'Requested',
  overdue: 'Overdue',
  'with-you': 'With you',
  'checked-out': 'Checked out',
  damaged: 'Damaged',
  lost: 'Lost',
  retired: 'Retired',
};

/** Worker-row copy from the demo's tool list. */
export const workerStatusLabel: Record<StatusTone, string> = {
  'in-stock': 'Available',
  requested: 'Requested',
  overdue: 'Overdue',
  'with-you': 'With you',
  'checked-out': 'In use',
  damaged: 'Damaged',
  lost: 'Lost',
  retired: 'Retired',
};

export const assetLabel = (asset: Asset & Pick<Model<'AssetView'>, 'lifecycle'>) =>
  asset.lifecycle === 'disposed' ? 'Disposed' : statusLabel[toolStatus(asset)];

/**
 * The status as the viewer reads it: what they can take, what they already hold, and what
 * someone else has. A tool the viewer holds reads "With you", never the same "Checked out" as a
 * coworker's.
 */
export function viewerStatus(
  asset: Asset & Pick<Model<'AssetView'>, 'lifecycle'>,
  membershipId: string,
): { tone: StatusTone; label: string } {
  const tone = toolStatus(asset);
  if (asset.lifecycle === 'disposed') return { tone, label: 'Disposed' };
  if (tone === 'checked-out' && asset.holder_membership_id === membershipId)
    return { tone: 'with-you', label: 'With you' };
  return { tone, label: tone === 'in-stock' ? 'Available' : statusLabel[tone] };
}

/**
 * Photo URL, or null so ToolPhoto shows its placeholder. Lists use the 320px
 * thumbnail, sheets the 1280px display copy; only "view photo" links fetch
 * the camera original. Field crews often browse on weak cellular signal.
 */
export type PhotoSize = 'thumb' | 'display' | 'original';
export const photoSrc = (companyId: string, photoId: string | null | undefined, size: PhotoSize = 'thumb') =>
  photoId ? `/api/companies/${companyId}/files/${photoId}${size === 'original' ? '' : `?size=${size}`}` : null;
