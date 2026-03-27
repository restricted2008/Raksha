// RAKSHA SOS - Configuration
// Environment-specific configuration for React Native

import { Platform } from 'react-native';

// Determine if we're in production
const IS_PRODUCTION = !__DEV__;

// API Configuration
export const API_CONFIG = {
  // Production URL - Update this before release
  BASE_URL: __DEV__
    ? Platform.select({
        ios: 'http://localhost:5000',
        android: 'http://10.0.2.2:5000', // Android emulator localhost
        default: 'http://localhost:5000',
      })
    : 'https://api.raksha-sos.azurecontainerapps.io', // Azure Container Apps URL

  TIMEOUT: 30000, // 30 seconds
  RETRY_ATTEMPTS: 3,
  RETRY_DELAY: 1000, // 1 second

  ENDPOINTS: {
    // Auth
    REGISTER: '/api/users/register',
    VERIFY_OTP: '/api/users/verify-phone',
    PROFILE: '/api/users/profile',
    DELETE_ACCOUNT: '/api/users/delete',

    // SOS
    TRIGGER_SOS: '/api/sos/trigger',
    INCIDENT_STATUS: '/api/sos/incident',
    CANCEL_SOS: '/api/sos/cancel',

    // Contacts
    CONTACTS: '/api/contacts',

    // Evidence
    UPLOAD_EVIDENCE: '/api/evidence/upload',
    LIST_EVIDENCE: '/api/evidence/list',

    // Dashboard
    MY_INCIDENTS: '/api/dashboard/incidents',
    STATS: '/api/dashboard/stats',

    // FIR
    GENERATE_FIR: '/api/fir/generate',

    // NGO
    NEARBY_NGOS: '/api/ngo/nearby',

    // Health
    HEALTH: '/health',
  },
};

// App Configuration
export const APP_CONFIG = {
  APP_NAME: 'RAKSHA SOS',
  VERSION: '1.0.0',
  BUILD_NUMBER: '1',
  BUNDLE_ID: {
    ios: 'org.raksha.sos',
    android: 'com.rakshasos',
  },

  // SOS Settings
  SOS_SHAKE_THRESHOLD: 3, // Number of shakes to trigger
  SOS_COUNTDOWN_SECONDS: 5, // Countdown before sending
  SOS_AUDIO_RECORD_SECONDS: 60, // Audio recording duration
  SOS_LOCATION_TIMEOUT: 15000, // Location fetch timeout
  SOS_MAX_CONTACTS: 5, // Maximum emergency contacts

  // Location Settings
  LOCATION_UPDATE_INTERVAL: 10000, // 10 seconds
  LOCATION_FAST_INTERVAL: 5000, // 5 seconds
  LOCATION_DISTANCE_FILTER: 10, // meters
  LOCATION_HIGH_ACCURACY: true,

  // Cache Settings
  CACHE_DURATION: 5 * 60 * 1000, // 5 minutes
  MAX_OFFLINE_EVENTS: 50,

  // Storage Keys
  STORAGE_KEYS: {
    AUTH_TOKEN: '@raksha_auth_token',
    REFRESH_TOKEN: '@raksha_refresh_token',
    USER_DATA: '@raksha_user_data',
    EMERGENCY_CONTACTS: '@raksha_contacts',
    LAST_LOCATION: '@raksha_last_location',
    SOS_SETTINGS: '@raksha_sos_settings',
    ONBOARDING_COMPLETE: '@raksha_onboarding',
    OFFLINE_QUEUE: '@raksha_offline_queue',
    APP_PREFERENCES: '@raksha_preferences',
  },

  // Feature Flags
  FEATURES: {
    SHAKE_TO_SOS: true,
    VOICE_ACTIVATION: false, // Coming soon
    AUTO_RECORDING: true,
    BACKGROUND_LOCATION: true,
    PUSH_NOTIFICATIONS: true,
    BIOMETRIC_AUTH: false, // Coming soon
  },

  // Support
  SUPPORT_EMAIL: 'support@raksha-sos.org',
  PRIVACY_POLICY_URL: 'https://raksha-sos.org/privacy',
  TERMS_URL: 'https://raksha-sos.org/terms',
  HELP_URL: 'https://raksha-sos.org/help',
};

// Emergency Numbers (India)
export const EMERGENCY_NUMBERS = {
  POLICE: '100',
  AMBULANCE: '108',
  FIRE: '101',
  WOMEN_HELPLINE: '181',
  CHILD_HELPLINE: '1098',
  NATIONAL_EMERGENCY: '112',
  CYBER_CRIME: '1930',
};

// Colors - Design System
export const COLORS = {
  // Brand Colors
  PRIMARY: '#DC2626', // RAKSHA Red
  PRIMARY_LIGHT: '#FEE2E2',
  PRIMARY_DARK: '#B91C1C',

  // Secondary Colors
  SECONDARY: '#1F2937',
  SECONDARY_LIGHT: '#374151',

  // Status Colors
  SUCCESS: '#10B981',
  SUCCESS_LIGHT: '#D1FAE5',
  WARNING: '#F59E0B',
  WARNING_LIGHT: '#FEF3C7',
  DANGER: '#EF4444',
  DANGER_LIGHT: '#FEE2E2',
  INFO: '#3B82F6',
  INFO_LIGHT: '#DBEAFE',

  // Neutral Colors
  WHITE: '#FFFFFF',
  BLACK: '#000000',
  TRANSPARENT: 'transparent',

  // Gray Scale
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

  // Semantic Aliases
  BACKGROUND: '#F9FAFB',
  SURFACE: '#FFFFFF',
  TEXT_PRIMARY: '#111827',
  TEXT_SECONDARY: '#6B7280',
  TEXT_DISABLED: '#9CA3AF',
  BORDER: '#E5E7EB',
  DIVIDER: '#F3F4F6',
};

// Typography
export const TYPOGRAPHY = {
  FONT_FAMILY: Platform.select({
    ios: 'System',
    android: 'Roboto',
    default: 'System',
  }),
  FONT_SIZES: {
    xs: 10,
    sm: 12,
    md: 14,
    lg: 16,
    xl: 18,
    '2xl': 20,
    '3xl': 24,
    '4xl': 28,
    '5xl': 32,
  },
  FONT_WEIGHTS: {
    normal: '400' as const,
    medium: '500' as const,
    semibold: '600' as const,
    bold: '700' as const,
  },
  LINE_HEIGHTS: {
    tight: 1.25,
    normal: 1.5,
    relaxed: 1.75,
  },
};

// Spacing
export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  '2xl': 24,
  '3xl': 32,
  '4xl': 40,
  '5xl': 48,
};

// Border Radius
export const BORDER_RADIUS = {
  sm: 4,
  md: 8,
  lg: 12,
  xl: 16,
  full: 9999,
};

// Shadows (iOS)
export const SHADOWS = {
  sm: {
    shadowColor: COLORS.BLACK,
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 2,
    elevation: 1,
  },
  md: {
    shadowColor: COLORS.BLACK,
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 4,
    elevation: 3,
  },
  lg: {
    shadowColor: COLORS.BLACK,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.15,
    shadowRadius: 8,
    elevation: 6,
  },
  xl: {
    shadowColor: COLORS.BLACK,
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.2,
    shadowRadius: 16,
    elevation: 10,
  },
};

// Export environment flag
export const IS_DEV = __DEV__;
export const IS_PROD = IS_PRODUCTION;
