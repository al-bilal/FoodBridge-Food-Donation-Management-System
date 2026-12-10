import { Component, type ReactNode } from 'react';

/** Shows a way out instead of a blank page if rendering ever fails. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="empty" role="alert">
        <h1>Something went wrong</h1>
        <p>The page could not be displayed.</p>
        <button type="button" className="btn btn-primary" onClick={() => location.assign('/')}>
          Reload FoodBridge
        </button>
      </div>
    );
  }
}
