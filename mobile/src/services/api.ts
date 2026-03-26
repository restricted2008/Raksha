import axios, { AxiosInstance, AxiosRequestConfig, AxiosError } from 'axios';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { API_CONFIG, APP_CONFIG } from '../config';

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_CONFIG.BASE_URL,
      timeout: API_CONFIG.TIMEOUT,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors() {
    // Request interceptor - add auth token
    this.client.interceptors.request.use(
      async (config) => {
        const token = await AsyncStorage.getItem(APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN);
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    // Response interceptor - handle errors
    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        if (error.response?.status === 401) {
          // Token expired - clear storage and redirect to login
          await AsyncStorage.multiRemove([
            APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN,
            APP_CONFIG.STORAGE_KEYS.USER_DATA,
          ]);
        }
        return Promise.reject(error);
      }
    );
  }

  // Auth APIs
  async register(data: { name: string; phone: string; aadhaar?: string }) {
    const response = await this.client.post(API_CONFIG.ENDPOINTS.REGISTER, data);
    return response.data;
  }

  async verifyOTP(phone: string, otp: string) {
    const response = await this.client.post(API_CONFIG.ENDPOINTS.VERIFY_OTP, { phone, otp });
    if (response.data.token) {
      await AsyncStorage.setItem(APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN, response.data.token);
      await AsyncStorage.setItem(APP_CONFIG.STORAGE_KEYS.USER_DATA, JSON.stringify(response.data.user));
    }
    return response.data;
  }

  async getProfile() {
    const response = await this.client.get(API_CONFIG.ENDPOINTS.PROFILE);
    return response.data;
  }

  async updateProfile(data: { name?: string; phone?: string }) {
    const response = await this.client.put(API_CONFIG.ENDPOINTS.PROFILE, data);
    return response.data;
  }

  // SOS APIs
  async triggerSOS(data: {
    latitude: number;
    longitude: number;
    accuracy?: number;
    trigger_method: 'button' | 'shake' | 'power' | 'voice' | 'widget';
  }) {
    const response = await this.client.post(API_CONFIG.ENDPOINTS.TRIGGER_SOS, data);
    return response.data;
  }

  async getIncidentStatus(incidentId: string) {
    const response = await this.client.get(`${API_CONFIG.ENDPOINTS.INCIDENT_STATUS}/${incidentId}`);
    return response.data;
  }

  // Contacts APIs
  async getContacts() {
    const response = await this.client.get(API_CONFIG.ENDPOINTS.CONTACTS);
    return response.data;
  }

  async addContact(data: { name: string; phone: string; relationship: string }) {
    const response = await this.client.post(API_CONFIG.ENDPOINTS.CONTACTS, data);
    return response.data;
  }

  async deleteContact(contactId: string) {
    const response = await this.client.delete(`${API_CONFIG.ENDPOINTS.CONTACTS}/${contactId}`);
    return response.data;
  }

  // Evidence APIs
  async uploadEvidence(incidentId: string, file: {
    uri: string;
    type: string;
    name: string;
  }) {
    const formData = new FormData();
    formData.append('incident_id', incidentId);
    formData.append('file', {
      uri: file.uri,
      type: file.type,
      name: file.name,
    } as any);

    const response = await this.client.post(API_CONFIG.ENDPOINTS.UPLOAD_EVIDENCE, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  // Dashboard APIs
  async getMyIncidents(page: number = 1, perPage: number = 20) {
    const response = await this.client.get(API_CONFIG.ENDPOINTS.MY_INCIDENTS, {
      params: { page, per_page: perPage },
    });
    return response.data;
  }

  // Health check
  async healthCheck() {
    const response = await this.client.get(API_CONFIG.ENDPOINTS.HEALTH);
    return response.data;
  }
}

export const apiService = new ApiService();
export default apiService;
