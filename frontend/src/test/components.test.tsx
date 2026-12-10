import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { FoodRequest, Role, User } from '../api/types';
import { AuthContext, type AuthState } from '../auth/authContext';
import { RequireRole } from '../auth/RequireRole';
import { ReasonDialog } from '../components/Dialog';
import { ReviewActions } from '../components/ReviewActions';
import { DonationBadge, RequestBadge } from '../components/StatusBadge';

// jsdom does not implement modal dialogs.
HTMLDialogElement.prototype.showModal = function showModal() {
  this.setAttribute('open', '');
};

afterEach(() => vi.unstubAllGlobals());

function signedInAs(role: Role | null): AuthState {
  return {
    user: role ? ({ role } as User) : null,
    loading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    setUser: vi.fn(),
  };
}

function guarded(role: Role | null) {
  render(
    <AuthContext.Provider value={signedInAs(role)}>
      <MemoryRouter initialEntries={['/admin']}>
        <Routes>
          <Route element={<RequireRole roles={['administrator']} />}>
            <Route path="/admin" element={<p>Admin area</p>} />
          </Route>
          <Route path="/login" element={<p>Sign-in page</p>} />
          <Route path="/donor" element={<p>Donor home</p>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe('role guard', () => {
  it('shows the page to the right role', () => {
    guarded('administrator');
    expect(screen.getByText('Admin area')).toBeInTheDocument();
  });

  it('sends visitors to sign in', () => {
    guarded(null);
    expect(screen.getByText('Sign-in page')).toBeInTheDocument();
  });

  it('sends other roles to their own home', () => {
    guarded('donor');
    expect(screen.getByText('Donor home')).toBeInTheDocument();
  });
});

describe('status badges', () => {
  it('always carry a text label, not only a colour', () => {
    render(
      <>
        <DonationBadge status="partially_requested" />
        <RequestBadge status="rejected" auto />
      </>,
    );
    expect(screen.getByText('Partially Requested')).toBeInTheDocument();
    expect(screen.getByText('Closed automatically')).toBeInTheDocument();
  });
});

describe('reason dialog', () => {
  it('will not submit without a reason', async () => {
    const onConfirm = vi.fn();
    render(
      <ReasonDialog
        title="Reject?"
        label="Reason"
        hint="Shown to the charity."
        confirmLabel="Reject"
        maxLength={300}
        busy={false}
        onConfirm={onConfirm}
        onClose={vi.fn()}
      />,
    );
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Reject' }));
    expect(onConfirm).not.toHaveBeenCalled();
    await user.type(screen.getByLabelText('Reason'), '  Already collected  ');
    await user.click(screen.getByRole('button', { name: 'Reject' }));
    expect(onConfirm).toHaveBeenCalledWith('Already collected');
  });
});

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
);

const request = (actions: Partial<FoodRequest['actions']>) =>
  ({
    id: 'REQ-1',
    food_name: 'Rice',
    quantity_label: '5 kg',
    charity: { name: 'Shelter' },
    actions: { can_approve: false, can_reject: false, can_complete: false, ...actions },
  }) as FoodRequest;

describe('administrator actions', () => {
  it('offers only what the server allows', () => {
    render(<ReviewActions request={request({ can_complete: true })} />, { wrapper });
    expect(screen.getByRole('button', { name: 'Mark completed' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument();
  });

  it('shows the server’s reason when an approval fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          new Response(
            JSON.stringify({ error: { code: 'conflict', message: 'Only 2 kg remain.' } }),
            { status: 409, headers: { 'Content-Type': 'application/json' } },
          ),
        ),
    );
    render(<ReviewActions request={request({ can_approve: true })} />, { wrapper });
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Approve' }));
    await user.click(screen.getByRole('button', { name: 'Approve request' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Only 2 kg remain.');
  });
});
