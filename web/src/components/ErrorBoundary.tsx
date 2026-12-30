import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Perde } from './Perde';

export class ErrorBoundary extends Component<{ children: ReactNode }, { broken: boolean }> {
  override state = { broken: false };
  static getDerivedStateFromError(): { broken: boolean } {
    return { broken: true };
  }
  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error(error, info.componentStack);
  }

  override render(): ReactNode {
    if (!this.state.broken) return this.props.children;
    return (
      <main className="page">
        <Perde>
          <h1 className="headline">Film koptu.</h1>
          <p>Sayfada bir hata oldu. Baştan başlamak düzeltir.</p>
        </Perde>
        <button className="button" onClick={() => location.reload()}>
          Baştan başla
        </button>
      </main>
    );
  }
}
