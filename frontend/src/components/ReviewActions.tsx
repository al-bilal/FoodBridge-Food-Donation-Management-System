// Administrator decisions on a request. Which buttons appear is decided by the
// server (request.actions).
import { useState } from 'react';
import { useReviewRequest } from '../api/queries';
import type { FoodRequest } from '../api/types';
import { Button } from './Button';
import { ConfirmDialog, ReasonDialog } from './Dialog';
import { useToast } from './toastContext';

type Action = 'approve' | 'reject' | 'complete';

export function ReviewActions({
  request,
  size = 'sm',
}: {
  request: FoodRequest;
  size?: 'sm' | 'md';
}) {
  const [action, setAction] = useState<Action | null>(null);
  const review = useReviewRequest();
  const notify = useToast();
  const { actions } = request;

  const open = (next: Action) => {
    review.reset();
    setAction(next);
  };
  const close = () => setAction(null);

  const run = (reason?: string) => {
    if (!action) return;
    // A promise, not a mutate() callback: the row may leave a filtered list (and
    // unmount) before the callback would run, and the message must still appear.
    review
      .mutateAsync({ id: request.id, action, reason })
      .then((result) => {
        const done = { approve: 'approved', reject: 'rejected', complete: 'marked completed' };
        const closed = result.auto_closed.length;
        notify(
          `Request ${done[action]}.` +
            (closed
              ? ` ${closed} other pending request${closed > 1 ? 's were' : ' was'} closed because not enough food remains.`
              : ''),
        );
        close();
      })
      .catch(() => {
        // Shown inside the dialog through review.error.
      });
  };

  if (!actions.can_approve && !actions.can_reject && !actions.can_complete) return null;
  const subject = `${request.charity.name} · ${request.quantity_label} of ${request.food_name}`;

  return (
    <div className="table-actions">
      {actions.can_approve && (
        <Button size={size} onClick={() => open('approve')}>
          Approve
        </Button>
      )}
      {actions.can_reject && (
        <Button size={size} variant="danger" onClick={() => open('reject')}>
          Reject
        </Button>
      )}
      {actions.can_complete && (
        <Button size={size} variant="secondary" onClick={() => open('complete')}>
          Mark completed
        </Button>
      )}

      {(action === 'approve' || action === 'complete') && (
        <ConfirmDialog
          title={action === 'approve' ? 'Approve this request?' : 'Confirm the handover'}
          confirmLabel={action === 'approve' ? 'Approve request' : 'Mark completed'}
          busy={review.isPending}
          error={review.error?.message}
          onConfirm={() => run()}
          onClose={close}
        >
          <p>
            <strong>{subject}</strong>
          </p>
          <p className="muted small">
            {action === 'approve'
              ? 'The quantity is reserved for this charity and both sides can see contact details.'
              : 'Confirm that the charity has collected the food.'}
          </p>
        </ConfirmDialog>
      )}
      {action === 'reject' && (
        <ReasonDialog
          title="Reject this request?"
          label="Reason for rejection"
          hint={`The charity sees this. (${subject})`}
          confirmLabel="Reject request"
          maxLength={300}
          busy={review.isPending}
          error={review.error?.message}
          onConfirm={run}
          onClose={close}
        />
      )}
    </div>
  );
}
