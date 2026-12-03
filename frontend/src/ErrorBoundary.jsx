import React from 'react';

// Catches any uncaught render error anywhere in the app and shows a recoverable
// screen instead of a blank white page with no way back. This is exactly the class
// of bug that caused the "white screen, no way to go back" crash -- a raw object
// rendered as JSX text threw an uncaught error with nothing to catch it. This won't
// prevent bugs, but it guarantees a bug can never fully strand the user again.
export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, info) {
    console.error('Uncaught render error:', error, info);
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
    // Full reload is the safest recovery -- clears whatever bad state triggered this.
    window.location.href = window.location.origin + window.location.pathname;
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-black text-white p-6">
          <div className="max-w-md text-center space-y-4">
            <h1 className="text-xl font-bold">Something went wrong</h1>
            <p className="text-sm text-zinc-400">
              A part of the app hit an unexpected error. Your project data is safe --
              click below to go back to the start.
            </p>
            <p className="text-[11px] text-zinc-600 font-mono break-words">
              {String(this.state.error?.message || this.state.error || '')}
            </p>
            <button
              onClick={this.handleReset}
              className="px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-bold transition-colors"
            >
              Go to Home Page
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
