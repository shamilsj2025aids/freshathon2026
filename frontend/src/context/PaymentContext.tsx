import React, { createContext, useMemo, useState } from 'react';
import { PaymentContextType, Project, TransactionStatus } from '../types';
import { paymentService } from '../services/paymentService';

export const PaymentContext = createContext<PaymentContextType | undefined>(undefined);

export const PaymentProvider = ({ children }: { children: React.ReactNode }) => {
  const [isPaymentOpen, setIsPaymentOpen] = useState(false);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [clientSecret, setClientSecret] = useState<string | null>(null);
  const [paymentStatus, setPaymentStatusState] = useState<TransactionStatus>('idle');
  const [paymentLoading, setPaymentLoading] = useState(false);
  const [paymentError, setPaymentError] = useState<string | null>(null);

  const preparePayment = async (projectId: string) => {
    setPaymentLoading(true);
    try {
      const payload = await paymentService.createPaymentIntent(projectId);
      setClientSecret(payload.clientSecret);
      setPaymentStatusState('pending');
      setPaymentError(null);
      return payload.clientSecret;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to prepare payment.';
      setPaymentError(message);
      setPaymentStatusState('failed');
      throw err;
    } finally {
      setPaymentLoading(false);
    }
  };

  const openPayment = async (project: Project) => {
    setActiveProject(project);
    setIsPaymentOpen(true);
    await preparePayment(project.id);
  };

  const closePayment = () => {
    setIsPaymentOpen(false);
    setActiveProject(null);
    setClientSecret(null);
    setPaymentError(null);
    setPaymentLoading(false);
  };

  const setPaymentStatus = (status: TransactionStatus) => {
    setPaymentStatusState(status);
  };

  const value = useMemo<PaymentContextType>(
    () => ({
      isPaymentOpen,
      activeProject,
      clientSecret,
      paymentStatus,
      paymentLoading,
      paymentError,
      openPayment,
      closePayment,
      preparePayment,
      setPaymentStatus,
    }),
    [activeProject, clientSecret, isPaymentOpen, paymentError, paymentLoading, paymentStatus]
  );

  return <PaymentContext.Provider value={value}>{children}</PaymentContext.Provider>;
};
