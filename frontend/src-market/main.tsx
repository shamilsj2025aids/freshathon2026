import ReactDOM from 'react-dom/client';
import App from './App';
import { AuthProvider } from './context/AuthContext';
import './styles/globals.css';

const TILT_TARGET_SELECTOR = '.glass-card, .metric-capsule';
const MAX_TILT_DEGREES = 8;

const applyTiltFromMouse = (event: MouseEvent) => {
  const target = (event.target as HTMLElement | null)?.closest<HTMLElement>(TILT_TARGET_SELECTOR);
  if (!target) {
    return;
  }

  const rect = target.getBoundingClientRect();
  const centerX = rect.left + rect.width / 2;
  const centerY = rect.top + rect.height / 2;
  const normalizedX = (event.clientX - centerX) / (rect.width / 2);
  const normalizedY = (event.clientY - centerY) / (rect.height / 2);
  const clampedX = Math.max(-1, Math.min(1, normalizedX));
  const clampedY = Math.max(-1, Math.min(1, normalizedY));
  const rotateX = clampedY * -MAX_TILT_DEGREES;
  const rotateY = clampedX * MAX_TILT_DEGREES;

  target.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg)`;
};

const resetTilt = () => {
  document.querySelectorAll<HTMLElement>(TILT_TARGET_SELECTOR).forEach((element) => {
    element.style.transform = 'perspective(1000px) rotateX(0deg) rotateY(0deg)';
  });
};

window.addEventListener('mousemove', applyTiltFromMouse);
window.addEventListener('mouseleave', resetTilt);

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <AuthProvider>
    <App />
  </AuthProvider>
);
