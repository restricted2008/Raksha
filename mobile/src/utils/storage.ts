// RAKSHA SOS - Secure Storage Utilities
import AsyncStorage from '@react-native-async-storage/async-storage';
import { APP_CONFIG } from '../config';

/**
 * Secure storage wrapper with JSON serialization
 */
class SecureStorage {
  /**
   * Store a value (auto-serializes objects)
   */
  async set<T>(key: string, value: T): Promise<void> {
    try {
      const serialized = typeof value === 'string' ? value : JSON.stringify(value);
      await AsyncStorage.setItem(key, serialized);
    } catch (error) {
      console.error(`Storage set error for ${key}:`, error);
      throw error;
    }
  }

  /**
   * Get a value (auto-deserializes JSON)
   */
  async get<T>(key: string): Promise<T | null> {
    try {
      const value = await AsyncStorage.getItem(key);
      if (value === null) return null;
      
      try {
        return JSON.parse(value) as T;
      } catch {
        return value as unknown as T;
      }
    } catch (error) {
      console.error(`Storage get error for ${key}:`, error);
      return null;
    }
  }

  /**
   * Remove a value
   */
  async remove(key: string): Promise<void> {
    try {
      await AsyncStorage.removeItem(key);
    } catch (error) {
      console.error(`Storage remove error for ${key}:`, error);
      throw error;
    }
  }

  /**
   * Remove multiple values
   */
  async removeMultiple(keys: string[]): Promise<void> {
    try {
      await AsyncStorage.multiRemove(keys);
    } catch (error) {
      console.error('Storage removeMultiple error:', error);
      throw error;
    }
  }

  /**
   * Clear all app storage
   */
  async clear(): Promise<void> {
    try {
      const keys = await AsyncStorage.getAllKeys();
      const appKeys = keys.filter(k => k.startsWith('@raksha'));
      await AsyncStorage.multiRemove(appKeys);
    } catch (error) {
      console.error('Storage clear error:', error);
      throw error;
    }
  }

  /**
   * Get all keys
   */
  async getAllKeys(): Promise<string[]> {
    try {
      const keys = await AsyncStorage.getAllKeys();
      return keys.filter(k => k.startsWith('@raksha'));
    } catch (error) {
      console.error('Storage getAllKeys error:', error);
      return [];
    }
  }
}

export const storage = new SecureStorage();

// Convenience functions for common operations
export const getAuthToken = (): Promise<string | null> => 
  storage.get(APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN);

export const setAuthToken = (token: string): Promise<void> => 
  storage.set(APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN, token);

export const clearAuthToken = (): Promise<void> => 
  storage.remove(APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN);

export const getUserData = <T>(): Promise<T | null> => 
  storage.get(APP_CONFIG.STORAGE_KEYS.USER_DATA);

export const setUserData = <T>(data: T): Promise<void> => 
  storage.set(APP_CONFIG.STORAGE_KEYS.USER_DATA, data);

export const getLastLocation = (): Promise<{ latitude: number; longitude: number } | null> =>
  storage.get(APP_CONFIG.STORAGE_KEYS.LAST_LOCATION);

export const setLastLocation = (location: { latitude: number; longitude: number }): Promise<void> =>
  storage.set(APP_CONFIG.STORAGE_KEYS.LAST_LOCATION, location);

export const clearAllUserData = async (): Promise<void> => {
  await storage.removeMultiple([
    APP_CONFIG.STORAGE_KEYS.AUTH_TOKEN,
    APP_CONFIG.STORAGE_KEYS.USER_DATA,
    APP_CONFIG.STORAGE_KEYS.EMERGENCY_CONTACTS,
  ]);
};

export default storage;
