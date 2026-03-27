# 📱 Mobile App - Azure API Integration Guide

> **Complete guide for integrating RAKSHA mobile app with Azure backend**

## Table of Contents

1. [API Configuration](#1-api-configuration)
2. [Authentication Flow](#2-authentication-flow)
3. [SOS Integration](#3-sos-integration)
4. [Evidence Upload](#4-evidence-upload)
5. [Push Notifications](#5-push-notifications)
6. [Offline Support](#6-offline-support)
7. [Error Handling](#7-error-handling)
8. [Testing](#8-testing)

---

## 1. API Configuration

### 1.1 Environment Setup

Create `mobile/src/config/environments.ts`:

```typescript
export interface Environment {
  name: string;
  apiUrl: string;
  wsUrl: string;
  storageUrl: string;
  sentryDsn?: string;
}

export const environments: Record<string, Environment> = {
  development: {
    name: 'Development',
    apiUrl: 'http://localhost:5000',
    wsUrl: 'ws://localhost:5000',
    storageUrl: 'http://localhost:5000/uploads',
  },
  staging: {
    name: 'Staging',
    apiUrl: 'https://raksha-api-staging.azurecontainerapps.io',
    wsUrl: 'wss://raksha-api-staging.azurecontainerapps.io',
    storageUrl: 'https://rakshastoragestaging.blob.core.windows.net',
  },
  production: {
    name: 'Production',
    apiUrl: 'https://raksha-api.azurecontainerapps.io',
    wsUrl: 'wss://raksha-api.azurecontainerapps.io',
    storageUrl: 'https://rakshastorageprod.blob.core.windows.net',
    sentryDsn: 'https://xxx@sentry.io/xxx',
  },
};

// Select environment based on build
export const currentEnv: Environment = __DEV__ 
  ? environments.development 
  : environments.production;
```

### 1.2 API Client Configuration

Update `mobile/src/services/api.ts`:

```typescript
import axios, { AxiosInstance, AxiosError, AxiosRequestConfig } from 'axios';
import AsyncStorage from '@react-native-async-storage/async-storage';
import NetInfo from '@react-native-community/netinfo';
import { currentEnv } from '../config/environments';
import { APP_CONFIG } from '../config';
import { offlineQueue } from './offline';

// Types
interface ApiResponse<T> {
  data: T;
  message?: string;
  error?: string;
}

interface RetryConfig {
  retries: number;
  delay: number;
  shouldRetry: (error: AxiosError) => boolean;
}

// Default retry configuration
const defaultRetryConfig: RetryConfig = {
  retries: 3,
  delay: 1000,
  shouldRetry: (error) => {
    // Retry on network errors or 5xx server errors
    return !error.response || (error.response.status >= 500 && error.response.status < 600);
  },
};

class ApiService {
  private client: AxiosInstance;
  private refreshPromise: Promise<string> | null = null;

  constructor() {
    this.client = axios.create({
      baseURL: currentEnv.apiUrl,
      timeout: APP_CONFIG.API_TIMEOUT || 30000,
      headers: {
        'Content-Type': 'application/json',
        'X-App-Version': APP_CONFIG.VERSION,
        'X-Platform': Platform.OS,
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors() {
    // Request interceptor
    this.client.interceptors.request.use(
      async (config) => {
        // Check network status
        const netInfo = await NetInfo.fetch();
        if (!netInfo.isConnected) {
          throw new Error('No internet connection');
        }

        // Add auth token
        const token = await AsyncStorage.getItem(APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN);
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }

        // Add request ID for tracing
        config.headers['X-Request-ID'] = this.generateRequestId();

        return config;
      },
      (error) => Promise.reject(error)
    );

    // Response interceptor
    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        const originalRequest = error.config as AxiosRequestConfig & { _retry?: boolean };

        // Handle 401 - Token expired
        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true;

          try {
            const newToken = await this.refreshToken();
            if (newToken && originalRequest.headers) {
              originalRequest.headers.Authorization = `Bearer ${newToken}`;
              return this.client(originalRequest);
            }
          } catch (refreshError) {
            // Refresh failed - logout user
            await this.logout();
            throw refreshError;
          }
        }

        // Handle rate limiting
        if (error.response?.status === 429) {
          const retryAfter = error.response.headers['retry-after'];
          throw new Error(`Rate limited. Please try again in ${retryAfter || '60'} seconds.`);
        }

        return Promise.reject(error);
      }
    );
  }

  // Token refresh with deduplication
  private async refreshToken(): Promise<string | null> {
    if (this.refreshPromise) {
      return this.refreshPromise;
    }

    this.refreshPromise = (async () => {
      try {
        const refreshToken = await AsyncStorage.getItem(APP_CONFIG.STORAGE_KEYS.REFRESH_TOKEN);
        if (!refreshToken) {
          throw new Error('No refresh token');
        }

        const response = await axios.post(`${currentEnv.apiUrl}/api/users/refresh`, {
          refresh_token: refreshToken,
        });

        const { token, refresh_token: newRefreshToken } = response.data;
        
        await AsyncStorage.multiSet([
          [APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN, token],
          [APP_CONFIG.STORAGE_KEYS.REFRESH_TOKEN, newRefreshToken],
        ]);

        return token;
      } finally {
        this.refreshPromise = null;
      }
    })();

    return this.refreshPromise;
  }

  // Retry wrapper
  private async withRetry<T>(
    fn: () => Promise<T>,
    config: RetryConfig = defaultRetryConfig
  ): Promise<T> {
    let lastError: Error | null = null;

    for (let attempt = 0; attempt <= config.retries; attempt++) {
      try {
        return await fn();
      } catch (error) {
        lastError = error as Error;
        
        if (attempt < config.retries && config.shouldRetry(error as AxiosError)) {
          await this.sleep(config.delay * Math.pow(2, attempt)); // Exponential backoff
          continue;
        }
        throw error;
      }
    }

    throw lastError;
  }

  private sleep(ms: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, ms));
  }

  private generateRequestId(): string {
    return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }

  private async logout(): Promise<void> {
    await AsyncStorage.multiRemove([
      APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN,
      APP_CONFIG.STORAGE_KEYS.REFRESH_TOKEN,
      APP_CONFIG.STORAGE_KEYS.USER_DATA,
    ]);
    // Emit logout event for navigation
  }

  // ==================== AUTH APIs ====================

  async register(data: { name: string; phone: string; aadhaar?: string }) {
    return this.withRetry(async () => {
      const response = await this.client.post('/api/users/register', data);
      return response.data;
    });
  }

  async verifyOTP(phone: string, otp: string) {
    const response = await this.client.post('/api/users/verify-phone', { phone, otp });
    
    if (response.data.token) {
      await AsyncStorage.multiSet([
        [APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN, response.data.token],
        [APP_CONFIG.STORAGE_KEYS.REFRESH_TOKEN, response.data.refresh_token || ''],
        [APP_CONFIG.STORAGE_KEYS.USER_DATA, JSON.stringify(response.data.user)],
      ]);
    }
    
    return response.data;
  }

  async resendOTP(phone: string) {
    return this.withRetry(async () => {
      const response = await this.client.post('/api/users/resend-otp', { phone });
      return response.data;
    });
  }

  async getProfile() {
    return this.withRetry(async () => {
      const response = await this.client.get('/api/users/profile');
      return response.data;
    });
  }

  async updateProfile(data: { name?: string; phone?: string }) {
    const response = await this.client.put('/api/users/profile', data);
    return response.data;
  }

  // ==================== SOS APIs ====================

  async triggerSOS(data: {
    latitude: number;
    longitude: number;
    accuracy?: number;
    trigger_method: 'button' | 'shake' | 'power' | 'voice' | 'widget';
    audio_url?: string;
  }) {
    // Check network - if offline, queue for later
    const netInfo = await NetInfo.fetch();
    if (!netInfo.isConnected) {
      await offlineQueue.enqueue({
        type: 'sos',
        payload: data,
      });
      throw new Error('SOS queued - will send when online');
    }

    // SOS is critical - use aggressive retry
    return this.withRetry(
      async () => {
        const response = await this.client.post('/api/sos/trigger', data);
        return response.data;
      },
      {
        retries: 5,
        delay: 500,
        shouldRetry: () => true, // Always retry SOS
      }
    );
  }

  async getIncidentStatus(incidentId: string) {
    return this.withRetry(async () => {
      const response = await this.client.get(`/api/sos/incident/${incidentId}`);
      return response.data;
    });
  }

  async cancelSOS(incidentId: string) {
    const response = await this.client.post(`/api/sos/cancel/${incidentId}`);
    return response.data;
  }

  async updateLocation(incidentId: string, location: { latitude: number; longitude: number }) {
    const response = await this.client.post(`/api/sos/location/${incidentId}`, location);
    return response.data;
  }

  // ==================== CONTACTS APIs ====================

  async getContacts() {
    return this.withRetry(async () => {
      const response = await this.client.get('/api/contacts');
      return response.data;
    });
  }

  async addContact(data: { name: string; phone: string; relationship: string }) {
    const response = await this.client.post('/api/contacts', data);
    return response.data;
  }

  async updateContact(contactId: string, data: { name?: string; phone?: string; relationship?: string }) {
    const response = await this.client.put(`/api/contacts/${contactId}`, data);
    return response.data;
  }

  async deleteContact(contactId: string) {
    const response = await this.client.delete(`/api/contacts/${contactId}`);
    return response.data;
  }

  async setPrimaryContact(contactId: string) {
    const response = await this.client.post(`/api/contacts/${contactId}/primary`);
    return response.data;
  }

  // ==================== EVIDENCE APIs ====================

  async uploadEvidence(
    incidentId: string,
    file: { uri: string; type: string; name: string },
    onProgress?: (progress: number) => void
  ) {
    const formData = new FormData();
    formData.append('incident_id', incidentId);
    formData.append('file', {
      uri: file.uri,
      type: file.type,
      name: file.name,
    } as any);

    const response = await this.client.post('/api/evidence/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const progress = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(progress);
        }
      },
    });

    return response.data;
  }

  async listEvidence(incidentId: string) {
    return this.withRetry(async () => {
      const response = await this.client.get(`/api/evidence/list/${incidentId}`);
      return response.data;
    });
  }

  // ==================== DASHBOARD APIs ====================

  async getMyIncidents(page: number = 1, perPage: number = 20) {
    return this.withRetry(async () => {
      const response = await this.client.get('/api/dashboard/incidents', {
        params: { page, per_page: perPage },
      });
      return response.data;
    });
  }

  async getStats() {
    return this.withRetry(async () => {
      const response = await this.client.get('/api/dashboard/stats');
      return response.data;
    });
  }

  // ==================== FIR APIs ====================

  async generateFIR(incidentId: string) {
    const response = await this.client.post(`/api/fir/generate/${incidentId}`);
    return response.data;
  }

  async downloadFIR(incidentId: string) {
    const response = await this.client.get(`/api/fir/download/${incidentId}`, {
      responseType: 'blob',
    });
    return response.data;
  }

  // ==================== NGO APIs ====================

  async getNearbyNGOs(latitude: number, longitude: number, radius: number = 50) {
    return this.withRetry(async () => {
      const response = await this.client.get('/api/ngo/nearby', {
        params: { latitude, longitude, radius },
      });
      return response.data;
    });
  }

  // ==================== HEALTH APIs ====================

  async healthCheck() {
    const response = await this.client.get('/health');
    return response.data;
  }
}

export const apiService = new ApiService();
export default apiService;
```

---

## 2. Authentication Flow

### 2.1 Registration & OTP Flow

```typescript
// screens/LoginScreen.tsx

import React, { useState } from 'react';
import { Alert } from 'react-native';
import apiService from '../services/api';

const LoginScreen = () => {
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [step, setStep] = useState<'phone' | 'otp'>('phone');
  const [loading, setLoading] = useState(false);

  const handleSendOTP = async () => {
    // Validate phone
    const formattedPhone = formatPhone(phone);
    if (!isValidPhone(formattedPhone)) {
      Alert.alert('Invalid Phone', 'Please enter a valid 10-digit number');
      return;
    }

    setLoading(true);
    try {
      // Try to register (will send OTP if new user or existing user)
      await apiService.register({ 
        name: 'User', 
        phone: formattedPhone 
      });
      setStep('otp');
      Alert.alert('OTP Sent', `Verification code sent to ${formattedPhone}`);
    } catch (error: any) {
      // If user exists, that's okay - OTP was still sent
      if (error.response?.status === 409) {
        setStep('otp');
        Alert.alert('OTP Sent', `Verification code sent to ${formattedPhone}`);
      } else {
        Alert.alert('Error', error.response?.data?.error || 'Failed to send OTP');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOTP = async () => {
    if (otp.length < 4) {
      Alert.alert('Invalid OTP', 'Please enter the complete code');
      return;
    }

    setLoading(true);
    try {
      const formattedPhone = formatPhone(phone);
      const response = await apiService.verifyOTP(formattedPhone, otp);
      // Token is automatically stored by apiService
      // Navigation will happen via AuthContext
    } catch (error: any) {
      if (error.response?.status === 400) {
        Alert.alert('Invalid OTP', 'The code is incorrect or expired');
      } else {
        Alert.alert('Error', error.response?.data?.error || 'Verification failed');
      }
    } finally {
      setLoading(false);
    }
  };

  const formatPhone = (text: string): string => {
    const cleaned = text.replace(/\D/g, '');
    if (cleaned.length === 10) return `+91${cleaned}`;
    if (cleaned.startsWith('91') && cleaned.length === 12) return `+${cleaned}`;
    return cleaned;
  };

  const isValidPhone = (phone: string): boolean => {
    return /^\+91\d{10}$/.test(phone);
  };

  // ... render
};
```

### 2.2 Token Management

```typescript
// context/AuthContext.tsx

import React, { createContext, useContext, useState, useEffect } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { APP_CONFIG } from '../config';
import apiService from '../services/api';

interface User {
  id: string;
  name: string;
  phone: string;
  is_verified: boolean;
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  loading: boolean;
  login: (phone: string, otp: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    checkAuth();
  }, []);

  const checkAuth = async () => {
    try {
      const [token, userData] = await Promise.all([
        AsyncStorage.getItem(APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN),
        AsyncStorage.getItem(APP_CONFIG.STORAGE_KEYS.USER_DATA),
      ]);

      if (token && userData) {
        setUser(JSON.parse(userData));
        
        // Verify token is still valid
        try {
          const profile = await apiService.getProfile();
          setUser(profile);
          await AsyncStorage.setItem(APP_CONFIG.STORAGE_KEYS.USER_DATA, JSON.stringify(profile));
        } catch (error) {
          // Token invalid - clear auth
          await logout();
        }
      }
    } catch (error) {
      console.error('Auth check failed:', error);
    } finally {
      setLoading(false);
    }
  };

  const login = async (phone: string, otp: string) => {
    const response = await apiService.verifyOTP(phone, otp);
    setUser(response.user);
  };

  const logout = async () => {
    await AsyncStorage.multiRemove([
      APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN,
      APP_CONFIG.STORAGE_KEYS.REFRESH_TOKEN,
      APP_CONFIG.STORAGE_KEYS.USER_DATA,
    ]);
    setUser(null);
  };

  const refreshUser = async () => {
    const profile = await apiService.getProfile();
    setUser(profile);
    await AsyncStorage.setItem(APP_CONFIG.STORAGE_KEYS.USER_DATA, JSON.stringify(profile));
  };

  return (
    <AuthContext.Provider value={{
      user,
      isAuthenticated: !!user,
      loading,
      login,
      logout,
      refreshUser,
    }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within AuthProvider');
  return context;
};
```

---

## 3. SOS Integration

### 3.1 Complete SOS Hook

```typescript
// hooks/useSOS.ts

import { useState, useEffect, useCallback, useRef } from 'react';
import { Vibration, Alert, Platform, AppState } from 'react-native';
import RNShake from 'react-native-shake';
import BackgroundGeolocation from 'react-native-background-geolocation';
import apiService from '../services/api';
import { notificationService } from '../services/notifications';
import { offlineQueue } from '../services/offline';
import { useLocation } from './useLocation';
import { APP_CONFIG } from '../config';

type SOSStatus = 'idle' | 'countdown' | 'sending' | 'sent' | 'error' | 'tracking';
type TriggerMethod = 'button' | 'shake' | 'power' | 'voice' | 'widget';

interface SOSState {
  isTriggered: boolean;
  countdown: number;
  incidentId: string | null;
  status: SOSStatus;
  error: string | null;
  contactsNotified: number;
}

export const useSOS = () => {
  const [state, setState] = useState<SOSState>({
    isTriggered: false,
    countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
    incidentId: null,
    status: 'idle',
    error: null,
    contactsNotified: 0,
  });

  const { getCurrentLocation, startWatching, stopWatching } = useLocation();
  const countdownRef = useRef<NodeJS.Timeout | null>(null);
  const trackingRef = useRef<NodeJS.Timeout | null>(null);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (countdownRef.current) clearInterval(countdownRef.current);
      if (trackingRef.current) clearInterval(trackingRef.current);
    };
  }, []);

  // Setup shake detection
  useEffect(() => {
    let shakeCount = 0;
    let shakeTimer: NodeJS.Timeout | null = null;

    const subscription = RNShake.addListener(() => {
      shakeCount++;
      
      // Reset shake count after 2 seconds
      if (shakeTimer) clearTimeout(shakeTimer);
      shakeTimer = setTimeout(() => { shakeCount = 0; }, 2000);

      // Trigger on 3 shakes
      if (shakeCount >= APP_CONFIG.SOS_SHAKE_THRESHOLD && state.status === 'idle') {
        shakeCount = 0;
        confirmAndTrigger('shake');
      }
    });

    return () => {
      subscription.remove();
      if (shakeTimer) clearTimeout(shakeTimer);
    };
  }, [state.status]);

  const confirmAndTrigger = (method: TriggerMethod) => {
    Alert.alert(
      '🚨 SOS Alert',
      'Send emergency alert to your contacts?',
      [
        { text: 'Cancel', style: 'cancel' },
        { 
          text: 'Send SOS', 
          style: 'destructive', 
          onPress: () => triggerSOS(method) 
        },
      ],
      { cancelable: true }
    );
  };

  const triggerSOS = useCallback(async (method: TriggerMethod = 'button') => {
    // Start countdown
    setState(prev => ({
      ...prev,
      isTriggered: true,
      status: 'countdown',
      countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
    }));

    // Vibrate pattern
    Vibration.vibrate([0, 500, 200, 500]);

    // Countdown
    let count = APP_CONFIG.SOS_COUNTDOWN_SECONDS;
    countdownRef.current = setInterval(() => {
      count--;
      setState(prev => ({ ...prev, countdown: count }));
      
      if (count <= 0) {
        clearInterval(countdownRef.current!);
        sendSOS(method);
      }
    }, 1000);
  }, []);

  const sendSOS = async (method: TriggerMethod) => {
    setState(prev => ({ ...prev, status: 'sending' }));

    try {
      // Get location
      const location = await getCurrentLocation();
      
      if (!location) {
        throw new Error('Could not get location');
      }

      // Send SOS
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
        contactsNotified: response.contacts_notified || 0,
      }));

      // Show notification
      notificationService.showSOSTriggered(response.incident_id);
      notificationService.showContactsNotified(response.contacts_notified || 0);

      // Long vibration to confirm
      Vibration.vibrate(1000);

      // Start location tracking
      startTracking(response.incident_id);

      return response;
    } catch (error: any) {
      const errorMessage = error.message || 'Failed to send SOS';
      
      setState(prev => ({
        ...prev,
        status: 'error',
        error: errorMessage,
      }));

      // If offline, the SOS was queued
      if (errorMessage.includes('queued')) {
        Alert.alert(
          '📡 No Connection',
          'Your SOS has been saved and will be sent automatically when you have internet connection.',
          [{ text: 'OK' }]
        );
      } else {
        throw error;
      }
    }
  };

  const startTracking = (incidentId: string) => {
    setState(prev => ({ ...prev, status: 'tracking' }));

    // Update location every 30 seconds
    trackingRef.current = setInterval(async () => {
      try {
        const location = await getCurrentLocation();
        if (location) {
          await apiService.updateLocation(incidentId, {
            latitude: location.latitude,
            longitude: location.longitude,
          });
        }
      } catch (error) {
        console.error('Location update failed:', error);
      }
    }, 30000);

    // Also start background location
    startWatching();
  };

  const cancelSOS = useCallback(() => {
    // Clear countdown
    if (countdownRef.current) {
      clearInterval(countdownRef.current);
      countdownRef.current = null;
    }

    // Cancel vibration
    Vibration.cancel();

    // Reset state
    setState({
      isTriggered: false,
      countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
      incidentId: null,
      status: 'idle',
      error: null,
      contactsNotified: 0,
    });
  }, []);

  const stopTracking = useCallback(async () => {
    // Clear tracking interval
    if (trackingRef.current) {
      clearInterval(trackingRef.current);
      trackingRef.current = null;
    }

    // Stop location watching
    stopWatching();

    // Mark incident as resolved
    if (state.incidentId) {
      try {
        await apiService.cancelSOS(state.incidentId);
      } catch (error) {
        console.error('Failed to resolve incident:', error);
      }
    }

    // Reset state
    setState({
      isTriggered: false,
      countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
      incidentId: null,
      status: 'idle',
      error: null,
      contactsNotified: 0,
    });
  }, [state.incidentId, stopWatching]);

  const resetSOS = useCallback(() => {
    setState({
      isTriggered: false,
      countdown: APP_CONFIG.SOS_COUNTDOWN_SECONDS,
      incidentId: null,
      status: 'idle',
      error: null,
      contactsNotified: 0,
    });
  }, []);

  return {
    ...state,
    triggerSOS,
    cancelSOS,
    stopTracking,
    resetSOS,
  };
};

export default useSOS;
```

---

## 4. Evidence Upload

### 4.1 Audio Recording

```typescript
// hooks/useAudioRecorder.ts

import { useState, useRef, useEffect } from 'react';
import AudioRecorderPlayer from 'react-native-audio-recorder-player';
import RNFS from 'react-native-fs';
import apiService from '../services/api';

interface AudioRecorderState {
  isRecording: boolean;
  recordTime: string;
  recordSecs: number;
  filePath: string | null;
}

export const useAudioRecorder = (incidentId: string | null) => {
  const [state, setState] = useState<AudioRecorderState>({
    isRecording: false,
    recordTime: '00:00',
    recordSecs: 0,
    filePath: null,
  });

  const audioRecorderPlayer = useRef(new AudioRecorderPlayer()).current;

  const startRecording = async () => {
    try {
      const path = `${RNFS.CachesDirectoryPath}/raksha_audio_${Date.now()}.m4a`;
      
      await audioRecorderPlayer.startRecorder(path);
      audioRecorderPlayer.addRecordBackListener((e) => {
        setState(prev => ({
          ...prev,
          recordSecs: e.currentPosition / 1000,
          recordTime: audioRecorderPlayer.mmssss(Math.floor(e.currentPosition)).slice(0, 5),
        }));
      });

      setState(prev => ({
        ...prev,
        isRecording: true,
        filePath: path,
      }));
    } catch (error) {
      console.error('Start recording error:', error);
      throw error;
    }
  };

  const stopRecording = async () => {
    try {
      const result = await audioRecorderPlayer.stopRecorder();
      audioRecorderPlayer.removeRecordBackListener();

      setState(prev => ({
        ...prev,
        isRecording: false,
      }));

      return result;
    } catch (error) {
      console.error('Stop recording error:', error);
      throw error;
    }
  };

  const uploadRecording = async () => {
    if (!state.filePath || !incidentId) {
      throw new Error('No recording or incident to upload');
    }

    try {
      const response = await apiService.uploadEvidence(incidentId, {
        uri: state.filePath,
        type: 'audio/m4a',
        name: `audio_${Date.now()}.m4a`,
      });

      // Clean up local file
      await RNFS.unlink(state.filePath);
      setState(prev => ({ ...prev, filePath: null }));

      return response;
    } catch (error) {
      console.error('Upload recording error:', error);
      throw error;
    }
  };

  // Auto-stop after max duration
  useEffect(() => {
    if (state.recordSecs >= 60) { // 60 seconds max
      stopRecording();
    }
  }, [state.recordSecs]);

  return {
    ...state,
    startRecording,
    stopRecording,
    uploadRecording,
  };
};
```

---

## 5. Push Notifications

### 5.1 Firebase Cloud Messaging Setup

```typescript
// services/fcm.ts

import messaging from '@react-native-firebase/messaging';
import AsyncStorage from '@react-native-async-storage/async-storage';
import apiService from './api';
import { notificationService } from './notifications';

class FCMService {
  async initialize() {
    // Request permission
    const authStatus = await messaging().requestPermission();
    const enabled =
      authStatus === messaging.AuthorizationStatus.AUTHORIZED ||
      authStatus === messaging.AuthorizationStatus.PROVISIONAL;

    if (enabled) {
      await this.registerToken();
      this.setupHandlers();
    }

    return enabled;
  }

  private async registerToken() {
    try {
      const token = await messaging().getToken();
      const storedToken = await AsyncStorage.getItem('@fcm_token');

      if (token !== storedToken) {
        // Register with backend
        await apiService.updateProfile({ fcm_token: token });
        await AsyncStorage.setItem('@fcm_token', token);
      }
    } catch (error) {
      console.error('FCM token registration failed:', error);
    }

    // Listen for token refresh
    messaging().onTokenRefresh(async (newToken) => {
      await apiService.updateProfile({ fcm_token: newToken });
      await AsyncStorage.setItem('@fcm_token', newToken);
    });
  }

  private setupHandlers() {
    // Foreground messages
    messaging().onMessage(async (remoteMessage) => {
      console.log('FCM foreground message:', remoteMessage);
      this.handleMessage(remoteMessage);
    });

    // Background/quit messages
    messaging().setBackgroundMessageHandler(async (remoteMessage) => {
      console.log('FCM background message:', remoteMessage);
      this.handleMessage(remoteMessage);
    });

    // Message opened app
    messaging().onNotificationOpenedApp((remoteMessage) => {
      console.log('Notification opened app:', remoteMessage);
      this.handleNotificationOpen(remoteMessage);
    });

    // App opened from quit state
    messaging().getInitialNotification().then((remoteMessage) => {
      if (remoteMessage) {
        console.log('Initial notification:', remoteMessage);
        this.handleNotificationOpen(remoteMessage);
      }
    });
  }

  private handleMessage(message: any) {
    const { data, notification } = message;

    switch (data?.type) {
      case 'sos_response':
        notificationService.showResponderEnRoute(
          data.responder_name,
          data.eta
        );
        break;
      case 'incident_resolved':
        notificationService.showIncidentResolved(data.incident_id);
        break;
      default:
        // Show generic notification
        if (notification) {
          notificationService.showGeneral(
            notification.title || 'RAKSHA',
            notification.body || ''
          );
        }
    }
  }

  private handleNotificationOpen(message: any) {
    const { data } = message;
    
    // Navigate based on notification type
    if (data?.incident_id) {
      // Navigate to incident detail
      // navigationRef.navigate('IncidentDetail', { incidentId: data.incident_id });
    }
  }
}

export const fcmService = new FCMService();
export default fcmService;
```

---

## 6. Offline Support

### 6.1 Offline Queue Implementation

See `mobile/src/services/offline.ts` - already created in previous step.

### 6.2 Network Status Hook

```typescript
// hooks/useNetwork.ts

import { useState, useEffect } from 'react';
import NetInfo, { NetInfoState } from '@react-native-community/netinfo';

export const useNetwork = () => {
  const [isConnected, setIsConnected] = useState<boolean | null>(null);
  const [connectionType, setConnectionType] = useState<string | null>(null);

  useEffect(() => {
    const unsubscribe = NetInfo.addEventListener((state: NetInfoState) => {
      setIsConnected(state.isConnected);
      setConnectionType(state.type);
    });

    // Get initial state
    NetInfo.fetch().then((state) => {
      setIsConnected(state.isConnected);
      setConnectionType(state.type);
    });

    return () => unsubscribe();
  }, []);

  return {
    isConnected,
    isOffline: isConnected === false,
    connectionType,
  };
};
```

---

## 7. Error Handling

### 7.1 Global Error Handler

```typescript
// utils/errorHandler.ts

import { Alert } from 'react-native';
import * as Sentry from '@sentry/react-native';

interface ApiError {
  code: string;
  message: string;
  details?: Record<string, any>;
}

const ERROR_MESSAGES: Record<string, string> = {
  NETWORK_ERROR: 'Please check your internet connection and try again.',
  AUTH_EXPIRED: 'Your session has expired. Please login again.',
  RATE_LIMITED: 'Too many requests. Please wait a moment and try again.',
  SERVER_ERROR: 'Something went wrong. Our team has been notified.',
  VALIDATION_ERROR: 'Please check your input and try again.',
  NOT_FOUND: 'The requested resource was not found.',
  FORBIDDEN: 'You do not have permission to perform this action.',
};

export const handleApiError = (error: any, showAlert: boolean = true): ApiError => {
  let code = 'UNKNOWN_ERROR';
  let message = 'An unexpected error occurred.';
  let details: Record<string, any> | undefined;

  if (error.response) {
    // Server responded with error
    const status = error.response.status;
    const data = error.response.data;

    switch (status) {
      case 400:
        code = 'VALIDATION_ERROR';
        message = data?.error || ERROR_MESSAGES.VALIDATION_ERROR;
        details = data?.details;
        break;
      case 401:
        code = 'AUTH_EXPIRED';
        message = ERROR_MESSAGES.AUTH_EXPIRED;
        break;
      case 403:
        code = 'FORBIDDEN';
        message = ERROR_MESSAGES.FORBIDDEN;
        break;
      case 404:
        code = 'NOT_FOUND';
        message = ERROR_MESSAGES.NOT_FOUND;
        break;
      case 429:
        code = 'RATE_LIMITED';
        message = ERROR_MESSAGES.RATE_LIMITED;
        break;
      default:
        if (status >= 500) {
          code = 'SERVER_ERROR';
          message = ERROR_MESSAGES.SERVER_ERROR;
          // Log to Sentry
          Sentry.captureException(error);
        }
    }
  } else if (error.request) {
    // No response received
    code = 'NETWORK_ERROR';
    message = ERROR_MESSAGES.NETWORK_ERROR;
  } else {
    // Request setup error
    message = error.message || message;
    Sentry.captureException(error);
  }

  const apiError: ApiError = { code, message, details };

  if (showAlert && code !== 'AUTH_EXPIRED') {
    Alert.alert('Error', message);
  }

  return apiError;
};

export const logError = (error: Error, context?: Record<string, any>) => {
  console.error('Error:', error);
  Sentry.captureException(error, { extra: context });
};
```

---

## 8. Testing

### 8.1 API Mock for Testing

```typescript
// __mocks__/services/api.ts

const mockUser = {
  id: 'test-user-id',
  name: 'Test User',
  phone: '+911234567890',
  is_verified: true,
};

const mockIncident = {
  id: 'test-incident-id',
  status: 'active',
  latitude: 12.9716,
  longitude: 77.5946,
  created_at: new Date().toISOString(),
};

export const apiService = {
  register: jest.fn().mockResolvedValue({ message: 'OTP sent' }),
  verifyOTP: jest.fn().mockResolvedValue({ token: 'mock-token', user: mockUser }),
  getProfile: jest.fn().mockResolvedValue(mockUser),
  triggerSOS: jest.fn().mockResolvedValue({ incident_id: mockIncident.id, contacts_notified: 3 }),
  getIncidentStatus: jest.fn().mockResolvedValue(mockIncident),
  getContacts: jest.fn().mockResolvedValue({ contacts: [] }),
  addContact: jest.fn().mockResolvedValue({ id: 'new-contact-id' }),
  healthCheck: jest.fn().mockResolvedValue({ status: 'healthy' }),
};

export default apiService;
```

### 8.2 Integration Test Example

```typescript
// __tests__/integration/sos.test.ts

import { renderHook, act } from '@testing-library/react-hooks';
import { useSOS } from '../../src/hooks/useSOS';
import apiService from '../../src/services/api';

jest.mock('../../src/services/api');

describe('SOS Integration', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should trigger SOS and notify contacts', async () => {
    const { result } = renderHook(() => useSOS());

    await act(async () => {
      await result.current.triggerSOS('button');
    });

    expect(apiService.triggerSOS).toHaveBeenCalledWith(
      expect.objectContaining({
        trigger_method: 'button',
      })
    );
    
    expect(result.current.status).toBe('sent');
    expect(result.current.incidentId).toBeDefined();
  });

  it('should handle offline SOS', async () => {
    (apiService.triggerSOS as jest.Mock).mockRejectedValueOnce(
      new Error('SOS queued - will send when online')
    );

    const { result } = renderHook(() => useSOS());

    await act(async () => {
      try {
        await result.current.triggerSOS('button');
      } catch (error) {
        // Expected
      }
    });

    expect(result.current.status).toBe('error');
    expect(result.current.error).toContain('queued');
  });
});
```

---

## Quick Reference

### API Endpoints

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/users/register` | POST | No | Register/send OTP |
| `/api/users/verify-phone` | POST | No | Verify OTP |
| `/api/users/profile` | GET/PUT | Yes | User profile |
| `/api/sos/trigger` | POST | Yes | Trigger SOS |
| `/api/sos/incident/:id` | GET | Yes | Get incident |
| `/api/contacts` | GET/POST | Yes | Contacts CRUD |
| `/api/evidence/upload` | POST | Yes | Upload evidence |
| `/api/dashboard/incidents` | GET | Yes | User incidents |
| `/health` | GET | No | Health check |

### Error Codes

| Code | HTTP | Description |
|------|------|-------------|
| `VALIDATION_ERROR` | 400 | Invalid input |
| `AUTH_EXPIRED` | 401 | Token expired |
| `FORBIDDEN` | 403 | No permission |
| `NOT_FOUND` | 404 | Resource not found |
| `RATE_LIMITED` | 429 | Too many requests |
| `SERVER_ERROR` | 500+ | Server error |

---

**Last Updated:** March 2026
