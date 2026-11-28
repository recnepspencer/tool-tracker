import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { useModalFocusTrap } from './experience/use-modal-focus-trap';
import { codeFromScan } from './unit-code';
import './experience/unit-codes.css';

// Decoding a full camera frame is slow on older phones; a label fills the frame anyway.
const MAX_EDGE = 720;

/**
 * A full-screen camera view that reads a tool label. It reports the first code
 * it sees and leaves closing to its owner.
 */
export function CodeScanner({ onCode, onClose }: { onCode(code: string): void; onClose(): void }) {
  const panel = useRef<HTMLElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const report = useRef(onCode);
  const [problem, setProblem] = useState('');
  useModalFocusTrap(true, onClose, panel);
  useEffect(() => {
    report.current = onCode;
  }, [onCode]);
  useEffect(() => {
    let stopped = false;
    let frame = 0;
    let stream: MediaStream | undefined;
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d', { willReadFrequently: true });
    async function start() {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('unsupported');
      const [{ default: jsQR }, media] = await Promise.all([
        import('jsqr'),
        navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false }),
      ]);
      stream = media;
      const element = video.current;
      if (stopped || !element || !context) return media.getTracks().forEach((track) => track.stop());
      element.srcObject = media;
      await element.play();
      const read = () => {
        if (stopped) return;
        const { videoWidth, videoHeight } = element;
        if (videoWidth && videoHeight) {
          const scale = Math.min(1, MAX_EDGE / Math.max(videoWidth, videoHeight));
          canvas.width = Math.round(videoWidth * scale);
          canvas.height = Math.round(videoHeight * scale);
          context.drawImage(element, 0, 0, canvas.width, canvas.height);
          const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
          const found = jsQR(pixels.data, pixels.width, pixels.height, { inversionAttempts: 'dontInvert' });
          const code = found ? codeFromScan(found.data) : '';
          if (code) {
            stopped = true;
            report.current(code);
            return;
          }
        }
        frame = requestAnimationFrame(read);
      };
      frame = requestAnimationFrame(read);
    }
    start().catch(() => {
      if (!stopped) setProblem('The camera is not available here. Type the code or attach a photo instead.');
    });
    return () => {
      stopped = true;
      cancelAnimationFrame(frame);
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, []);
  return createPortal(
    <section ref={panel} className="code-scanner" role="dialog" aria-modal="true" aria-label="Scan the tool's label">
      <video ref={video} className="code-scanner__video" playsInline muted />
      {!problem && <span className="code-scanner__frame" aria-hidden="true" />}
      <p className="code-scanner__hint" role={problem ? 'alert' : undefined}>
        {problem || 'Point the camera at the QR code on the tool.'}
      </p>
      <button type="button" className="code-scanner__close" aria-label="Close scanner" onClick={onClose}>
        <X aria-hidden="true" />
      </button>
    </section>,
    document.body,
  );
}
