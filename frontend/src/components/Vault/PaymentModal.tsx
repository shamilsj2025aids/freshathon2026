import { FormEvent, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { CardElement, Elements, useElements, useStripe } from '@stripe/react-stripe-js';
import { loadStripe } from '@stripe/stripe-js';
import { Lock, ShieldCheck, X } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { usePayment } from '../../hooks/usePayment';
import { formatCurrency } from '../../utils/formatters';

const stripePromise = import.meta.env.VITE_STRIPE_PUBLISHABLE_KEY
  ? loadStripe(import.meta.env.VITE_STRIPE_PUBLISHABLE_KEY)
  : null;

const cardElementOptions = {
  style: {
    base: {
      color: '#f8fafc',
      fontFamily: '"Trebuchet MS", "Segoe UI", sans-serif',
      fontSize: '16px',
      '::placeholder': {
        color: '#64748b',
      },
    },
    invalid: {
      color: '#fda4af',
    },
  },
};

function PaymentForm({ onPaid }: { onPaid: () => Promise<void> }) {
  const stripe = useStripe();
  const elements = useElements();
  const { user } = useAuth();
  const { activeProject, clientSecret, paymentLoading, paymentError, closePayment, setPaymentStatus } = usePayment();
  const [localError, setLocalError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!stripe || !elements || !clientSecret || !activeProject) {
      return;
    }

    const cardElement = elements.getElement(CardElement);
    if (!cardElement) {
      return;
    }

    setSubmitting(true);
    setLocalError(null);

    const result = await stripe.confirmCardPayment(clientSecret, {
      payment_method: {
        card: cardElement,
        billing_details: {
          name: user?.fullName ?? undefined,
          email: user?.email ?? undefined,
        },
      },
    });

    if (result.error) {
      setPaymentStatus('failed');
      setLocalError(result.error.message ?? 'Payment confirmation failed.');
      setSubmitting(false);
      return;
    }

    setPaymentStatus('pending');
    await onPaid();
    setSubmitting(false);
    closePayment();
  };

  if (!activeProject) {
    return null;
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div className="rounded-[1.5rem] border border-white/10 bg-slate-950/60 p-5">
        <p className="eyebrow">Secure release</p>
        <h3 className="mt-3 text-2xl text-white">{activeProject.title}</h3>
        <p className="mt-2 text-sm leading-7 text-slate-300">
          Confirm the payment to unlock the vault and release the protected delivery files.
        </p>
        <div className="mt-5 flex items-center justify-between rounded-2xl border border-amber-200/20 bg-amber-200/10 px-4 py-3">
          <span className="text-sm uppercase tracking-[0.25em] text-amber-100">Unlock amount</span>
          <strong className="text-xl text-white">{formatCurrency(activeProject.amountUsd, activeProject.currency)}</strong>
        </div>
      </div>

      <div className="rounded-[1.5rem] border border-white/10 bg-white/5 p-5">
        <CardElement options={cardElementOptions} />
      </div>

      {(paymentError || localError) && (
        <p className="rounded-2xl border border-rose-400/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          {paymentError || localError}
        </p>
      )}

      <button type="submit" disabled={!stripe || paymentLoading || submitting} className="primary-button w-full justify-center">
        <ShieldCheck className="h-4 w-4" />
        {submitting ? 'Confirming payment...' : 'Pay and unlock'}
      </button>
    </form>
  );
}

export default function PaymentModal({ onPaid }: { onPaid: () => Promise<void> }) {
  const { activeProject, clientSecret, isPaymentOpen, closePayment, paymentLoading } = usePayment();

  return (
    <AnimatePresence>
      {isPaymentOpen && activeProject && (
        <motion.div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 px-4 py-10 backdrop-blur-xl"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <motion.div
            initial={{ opacity: 0, y: 22, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 22, scale: 0.98 }}
            className="lux-panel relative w-full max-w-2xl rounded-[2rem] p-6 sm:p-8"
          >
            <button type="button" className="absolute right-5 top-5 rounded-full border border-white/10 bg-white/5 p-2 text-slate-300" onClick={closePayment}>
              <X className="h-4 w-4" />
            </button>

            <div className="mb-6 flex items-center gap-3">
              <div className="rounded-2xl border border-sky-200/20 bg-sky-300/10 p-3">
                <Lock className="h-5 w-5 text-sky-100" />
              </div>
              <div>
                <p className="eyebrow">Payment authorization</p>
                <h2 className="mt-2 text-2xl text-white">Unlock the project vault</h2>
              </div>
            </div>

            {!stripePromise ? (
              <p className="rounded-2xl border border-rose-400/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
                Stripe publishable key is missing from the frontend environment.
              </p>
            ) : paymentLoading || !clientSecret ? (
              <div className="rounded-[1.5rem] border border-white/10 bg-white/5 p-6 text-center text-sm text-slate-300">
                Preparing your secure payment sheet...
              </div>
            ) : (
              <Elements stripe={stripePromise}>
                <PaymentForm onPaid={onPaid} />
              </Elements>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
