import { Component, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: string;
}

class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: '' };

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error: error.message };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          style={{
            position: 'fixed',
            top: '50%',
            left: '50%',
            transform: 'translate(-50%,-50%)',
            background: '#1a0000',
            border: '1px solid red',
            borderRadius: '12px',
            padding: '2rem',
            zIndex: 99999,
            color: 'white',
            maxWidth: '400px',
            fontFamily: 'JetBrains Mono',
            fontSize: '0.75rem',
          }}
        >
          <div style={{ color: 'red', marginBottom: '0.5rem' }}>SETTINGS ERROR</div>
          {this.state.error}
        </div>
      );
    }
    return this.props.children;
  }
}

export default ErrorBoundary;