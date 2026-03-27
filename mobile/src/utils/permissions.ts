// RAKSHA SOS - Permission Utilities
import { Platform, PermissionsAndroid, Alert, Linking } from 'react-native';

export type PermissionType = 'location' | 'camera' | 'microphone' | 'storage' | 'notifications';

interface PermissionConfig {
  android: string;
  rationale: {
    title: string;
    message: string;
    buttonPositive: string;
    buttonNegative: string;
  };
}

const PERMISSION_CONFIGS: Record<PermissionType, PermissionConfig> = {
  location: {
    android: PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION,
    rationale: {
      title: 'Location Permission',
      message: 'RAKSHA needs location access to send your coordinates during emergencies.',
      buttonPositive: 'Allow',
      buttonNegative: 'Deny',
    },
  },
  camera: {
    android: PermissionsAndroid.PERMISSIONS.CAMERA,
    rationale: {
      title: 'Camera Permission',
      message: 'RAKSHA needs camera access to record evidence during emergencies.',
      buttonPositive: 'Allow',
      buttonNegative: 'Deny',
    },
  },
  microphone: {
    android: PermissionsAndroid.PERMISSIONS.RECORD_AUDIO,
    rationale: {
      title: 'Microphone Permission',
      message: 'RAKSHA needs microphone access to record audio evidence.',
      buttonPositive: 'Allow',
      buttonNegative: 'Deny',
    },
  },
  storage: {
    android: PermissionsAndroid.PERMISSIONS.WRITE_EXTERNAL_STORAGE,
    rationale: {
      title: 'Storage Permission',
      message: 'RAKSHA needs storage access to save evidence files.',
      buttonPositive: 'Allow',
      buttonNegative: 'Deny',
    },
  },
  notifications: {
    android: PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS,
    rationale: {
      title: 'Notification Permission',
      message: 'RAKSHA needs notification permission to alert you about emergencies.',
      buttonPositive: 'Allow',
      buttonNegative: 'Deny',
    },
  },
};

/**
 * Request a single permission
 */
export const requestPermission = async (type: PermissionType): Promise<boolean> => {
  if (Platform.OS !== 'android') {
    // iOS handles permissions through Info.plist and native dialogs
    return true;
  }

  const config = PERMISSION_CONFIGS[type];
  
  try {
    const result = await PermissionsAndroid.request(
      config.android as any,
      config.rationale
    );
    return result === PermissionsAndroid.RESULTS.GRANTED;
  } catch (error) {
    console.error(`Error requesting ${type} permission:`, error);
    return false;
  }
};

/**
 * Check if permission is granted
 */
export const checkPermission = async (type: PermissionType): Promise<boolean> => {
  if (Platform.OS !== 'android') {
    return true;
  }

  const config = PERMISSION_CONFIGS[type];
  
  try {
    const result = await PermissionsAndroid.check(config.android as any);
    return result;
  } catch (error) {
    console.error(`Error checking ${type} permission:`, error);
    return false;
  }
};

/**
 * Request multiple permissions at once
 */
export const requestMultiplePermissions = async (
  types: PermissionType[]
): Promise<Record<PermissionType, boolean>> => {
  const results: Record<PermissionType, boolean> = {} as any;

  for (const type of types) {
    results[type] = await requestPermission(type);
  }

  return results;
};

/**
 * Request all essential permissions for SOS functionality
 */
export const requestEssentialPermissions = async (): Promise<boolean> => {
  const results = await requestMultiplePermissions([
    'location',
    'microphone',
    'notifications',
  ]);

  // Location is mandatory
  if (!results.location) {
    Alert.alert(
      'Location Required',
      'RAKSHA needs location access to function. Please enable it in settings.',
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Open Settings', onPress: () => Linking.openSettings() },
      ]
    );
    return false;
  }

  return true;
};

/**
 * Show alert prompting user to enable permission in settings
 */
export const showPermissionDeniedAlert = (type: PermissionType): void => {
  const config = PERMISSION_CONFIGS[type];
  
  Alert.alert(
    `${config.rationale.title} Required`,
    `${config.rationale.message} Please enable it in your device settings.`,
    [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Open Settings', onPress: () => Linking.openSettings() },
    ]
  );
};
