import { useEffect } from 'react';

export function Notice({ message, onClose }: { message: string; onClose: () => void }) {
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(onClose, 3600);
    return () => window.clearTimeout(timer);
  }, [message, onClose]);
  return <div className={`notice ${message ? 'show' : ''}`} role="status">{message}</div>;
}
