import { useState, useEffect, useCallback } from 'react';
import { Vibration, Alert, Platform } from 'react-native';
import RNShake from 'react-native-shake';
import AsyncStorage from '@react-native-async-storage/async-storage';
import apiService from '../services/api';
import { useLocation } from './useLocation';
import { APP_CONFIG } from '../config';

interface SOSState {
  isTriggered: boolean;
  countdown: number;
  incidentId: string | null;
  status: 'idle' | 'countdown' | 'sending' | 'sent' | 'error';
  error: string | null;
}

export const useSOS = () => {
  const [state, setState] = useState<SOSState>({
    isTriggered: false,
    countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
    incidentId: null,
    status: 'idle',
    error: null,
  });

  const { getCurrentLocation } = useLocation();

  const triggerSOS = useCallback(async (method: 'button' | 'shake' | 'power' | 'voice' | 'widget' = 'button') => {
    setState(prev => ({ ...prev, status: 'countdown', isTriggered: true, countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS }));
    
    // Vibrate to confirm
    Vibration.vibrate([0, 500, 200, 500]);

    // Countdown
    for (let i = APP_CONFIG.SOS_COUNTDOWN_SECONDS; i > 0; i--) {
      await new Promise(resolve => setTimeout(resolve, 1000));
      setState(prev => ({ ...prev, countdown: i - 1 }));
    }

    // Get location and send SOS
    setState(prev => ({ ...prev, status: 'sending' }));
    
    try {
      const location = await getCurrentLocation();
      
      if (!location) {
        throw new Error('Could not get location. SOS sent without coordinates.');
      }

      const response = await apiService.triggerSOS({
        latitude: location.latitude,
        longitude: location.longitude,
        accuracy: location.accuracy || undefined,
        trigger_method: method,
      });

      setState(prev => ({
        ...prev,
        status: 'sent',
        incidentId: response.incident_id,
      }));

      // Long vibration to confirm sent
      Vibration.vibrate(1000);

      return response;
    } catch (error: any) {
      const errorMessage = error.response?.data?.error || error.message || 'Failed to send SOS';
      setState(prev => ({
        ...prev,
        status: 'error',
        error: errorMessage,
      }));
      throw error;
    }
  }, [getCurrentLocation]);

  const cancelSOS = useCallback(() => {
    setState({
      isTriggered: false,
      countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
      incidentId: null,
      status: 'idle',
      error: null,
    });
    Vibration.cancel();
  }, []);

  const resetSOS = useCallback(() => {
    setState({
      isTriggered: false,
      countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
      incidentId: null,
      status: 'idle',
      error: null,
    });
  }, []);

  // Setup shake detection
  useEffect(() => {
    const subscription = RNShake.addListener(() => {
      if (state.status === 'idle') {
        Alert.alert(
          '🚨 SOS Triggered!',
          'Shake detected. Send emergency alert?',
          [
            { text: 'Cancel', style: 'cancel' },
            { text: 'Send SOS', style: 'destructive', onPress: () => triggerSOS('shake') },
          ],
          { cancelable: true }
        );
      }
    });

    return () => {
      subscription.remove();
    };
  }, [state.status, triggerSOS]);

  return {
    ...state,
    triggerSOS,
    cancelSOS,
    resetSOS,
  };
};

export default useSOS;
