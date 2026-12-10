// Edit / expire / delete buttons for a donation's owner or an administrator.
import { PencilSimple, Trash } from '@phosphor-icons/react';
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { useDeleteDonation, useExpireDonation } from '../api/queries';
import type { DonationDetail } from '../api/types';
import { Button, ButtonLink } from './Button';
import { ConfirmDialog, ReasonDialog } from './Dialog';
import { useToast } from './toastContext';

export function DonationActions({
  donation,
  scope,
}: {
  donation: DonationDetail;
  scope: 'donor' | 'admin';
}) {
  const [dialog, setDialog] = useState<'delete' | 'expire' | null>(null);
  const remove = useDeleteDonation(scope);
  const expire = useExpireDonation(scope);
  const notify = useToast();
  const navigate = useNavigate();
  const { actions } = donation;
  const close = () => setDialog(null);

  return (
    <>
      {actions.can_edit && (
        <ButtonLink variant="secondary" to={`/donor/donations/${donation.id}/edit`}>
          <PencilSimple size={16} aria-hidden="true" />
          Edit
        </ButtonLink>
      )}
      {actions.can_expire && (
        <Button
          variant="secondary"
          onClick={() => {
            expire.reset();
            setDialog('expire');
          }}
        >
          Mark as expired
        </Button>
      )}
      {actions.can_delete && (
        <Button
          variant="danger"
          onClick={() => {
            remove.reset();
            setDialog('delete');
          }}
        >
          <Trash size={16} aria-hidden="true" />
          Delete
        </Button>
      )}

      {dialog === 'delete' && (
        <ConfirmDialog
          title="Delete this donation?"
          confirmLabel="Delete donation"
          tone="danger"
          busy={remove.isPending}
          error={remove.error?.message}
          onClose={close}
          onConfirm={() =>
            remove.mutate(donation.id, {
              onSuccess: (result) => {
                notify(result.message);
                void navigate(`/${scope}/donations`, { replace: true });
              },
            })
          }
        >
          <p>
            <strong>{donation.food_name}</strong> will be removed permanently.
          </p>
        </ConfirmDialog>
      )}
      {dialog === 'expire' && (
        <ReasonDialog
          title="Mark as expired?"
          label="Why is this food no longer available?"
          hint="Food already reserved stays reserved. Pending requests are closed."
          confirmLabel="Mark as expired"
          maxLength={200}
          busy={expire.isPending}
          error={expire.error?.message}
          onClose={close}
          onConfirm={(reason) =>
            expire.mutate(
              { id: donation.id, reason },
              {
                onSuccess: (result) => {
                  const closed = result.auto_closed.length;
                  notify(
                    `Marked as expired.${closed ? ` ${closed} pending request${closed > 1 ? 's' : ''} closed.` : ''}`,
                  );
                  close();
                },
              },
            )
          }
        />
      )}
    </>
  );
}
