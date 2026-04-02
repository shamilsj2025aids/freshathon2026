import { PaymentIntentPayload } from '../types';
import { apiClient } from './apiClient';

export const paymentService = {
  createPaymentIntent: (projectId: string) =>
    apiClient.request<PaymentIntentPayload>('/payments/create-intent', {
      method: 'POST',
      body: JSON.stringify({ projectId }),
    }),
};
