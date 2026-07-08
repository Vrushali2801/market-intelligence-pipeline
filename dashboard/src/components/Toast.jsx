export default function Toast({ message, type, show }) {
  const icon = type === 'success' ? '✓ ' : type === 'error' ? '✗ ' : 'ℹ ';
  return (
    <div className={`toast toast-${type}${show ? ' show' : ''}`}>
      {message ? icon + message : ''}
    </div>
  );
}
