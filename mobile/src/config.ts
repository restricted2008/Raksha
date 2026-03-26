// RAKSHA SOS - API Configuration
export const API_CONFIG = {
  // Change this to your production URL
  BASE_URL: __DEV__ 
    ? 'http://192.168.1.13:5000' 
    : 'https://api.raksha-sos.org',
  
  TIMEOUT: 30000,
  
  ENDPOINTS: {
    // Auth
    REGISTER: '/api/users/register',
    VERIFY_OTP: '/api/users/verify-phone',
    PROFILE: '/api/users/profile',
    
    // SOS
    TRIGGER_SOS: '/api/sos/trigger',
    INCIDENT_STATUS: '/api/sos/incident',
    
    // Contacts
    CONTACTS: '/api/contacts',
    
    // Evidence
    UPLOAD_EVIDENCE: '/api/evidence/upload',
    
    // Dashboard
    MY_INCIDENTS: '/api/dashboard/incidents',
    
    // Health
    HEALTH: '/health',
  },
};

// App Configuration
export const APP_CONFIG = {
  APP_NAME: 'RAKSHA SOS',
  VERSION: '1.0.0',
  
  // SOS Settings
  SOS_SHAKE_THRESHOLD: 3,
  SOS_COUNTDOWN_SECONDS: 5,
  SOS_AUDIO_RECORD_SECONDS: 60,
  
  // Location Settings
  LOCATION_UPDATE_INTERVAL: 10000, // 10 seconds
  LOCATION_FAST_INTERVAL: 5000,
  LOCATION_DISTANCE_FILTER: 10, // meters
  
  // Storage Keys
  STORAGE_KEYS: {
    AUTH_TOKEN: '@raksha_auth_token',
    USER_DATA: '@raksha_user_data',
    EMERGENCY_CONTACTS: '@raksha_contacts',
    LAST_LOCATION: '@raksha_last_location',
    SOS_SETTINGS: '@raksha_sos_settings',
  },
};

// Colors
export const COLORS = {
  PRIMARY: '#DC2626', // Red
  PRIMARY_DARK: '#B91C1C',
  SECONDARY: '#1F2937',
  SUCCESS: '#10B981',
  WARNING: '#F59E0B',
  DANGER: '#EF4444',
  WHITE: '#FFFFFF',
  BLACK: '#000000',
  GRAY: {
    50: '#F9FAFB',
    100: '#F3F4F6',
    200: '#E5E7EB',
    300: '#D1D5DB',
    400: '#9CA3AF',
    500: '#6B7280',
    600: '#4B5563',
    700: '#374151',
    800: '#1F2937',
    900: '#111827',
  },
};
