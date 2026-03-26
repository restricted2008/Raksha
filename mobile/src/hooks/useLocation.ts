import { useState, useEffect, useRef, useCallback } from 'react';
import Geolocation, { GeoPosition, GeoError } from '@react-native-community/geolocation';
import { PermissionsAndroid, Platform, Alert } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { APP_CONFIG } from '../config';

interface Location {
  latitude: number;
  longitude: number;
  accuracy: number | null;
  timestamp: number;
}

export const useLocation = () => {
  const [location, setLocation] = useState<Location | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const watchId = useRef<number | null>(null);

  const requestPermission = async (): Promise<boolean> => {
    if (Platform.OS === 'android') {
      try {
        const granted = await PermissionsAndroid.request(
          PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION,
          {
            title: 'RAKSHA Location Permission',
            message: 'RAKSHA needs access to your location for emergency alerts',
            buttonNeutral: 'Ask Me Later',
            buttonNegative: 'Cancel',
            buttonPositive: 'OK',
          }
        );
        return granted === PermissionsAndroid.RESULTS.GRANTED;
      } catch (err) {
        console.warn(err);
        return false;
      }
    }
    return true; // iOS handles permissions differently
  };

  const getCurrentLocation = useCallback(async (): Promise<Location | null> => {
    setLoading(true);
    setError(null);

    const hasPermission = await requestPermission();
    if (!hasPermission) {
      setError('Location permission denied');
      setLoading(false);
      return null;
    }

    return new Promise((resolve) => {
      Geolocation.getCurrentPosition(
        (position: GeoPosition) => {
          const loc: Location = {
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy: position.coords.accuracy,
            timestamp: position.timestamp,
          };
          setLocation(loc);
          setLoading(false);
          // Cache the location
          AsyncStorage.setItem(APP_CONFIG.STORAGE_KEYS.LAST_LOCATION, JSON.stringify(loc));
          resolve(loc);
        },
        (err: GeoError) => {
          setError(err.message);
          setLoading(false);
          // Try to return cached location
          AsyncStorage.getItem(APP_CONFIG.STORAGE_KEYS.LAST_LOCATION).then((cached) => {
            if (cached) {
              resolve(JSON.parse(cached));
            } else {
              resolve(null);
            }
          });
        },
        {
          enableHighAccuracy: true,
          timeout: 15000,
          maximumAge: 10000,
        }
      );
    });
  }, []);

  const startWatching = useCallback(async () => {
    const hasPermission = await requestPermission();
    if (!hasPermission) {
      setError('Location permission denied');
      return;
    }

    watchId.current = Geolocation.watchPosition(
      (position: GeoPosition) => {
        const loc: Location = {
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          accuracy: position.coords.accuracy,
          timestamp: position.timestamp,
        };
        setLocation(loc);
        AsyncStorage.setItem(APP_CONFIG.STORAGE_KEYS.LAST_LOCATION, JSON.stringify(loc));
      },
      (err: GeoError) => {
        setError(err.message);
      },
      {
        enableHighAccuracy: true,
        distanceFilter: APP_CONFIG.LOCATION_DISTANCE_FILTER,
        interval: APP_CONFIG.LOCATION_UPDATE_INTERVAL,
        fastestInterval: APP_CONFIG.LOCATION_FAST_INTERVAL,
      }
    );
  }, []);

  const stopWatching = useCallback(() => {
    if (watchId.current !== null) {
      Geolocation.clearWatch(watchId.current);
      watchId.current = null;
    }
  }, []);

  useEffect(() => {
    // Get initial location
    getCurrentLocation();

    return () => {
      stopWatching();
    };
  }, []);

  return {
    location,
    error,
    loading,
    getCurrentLocation,
    startWatching,
    stopWatching,
  };
};

export default useLocation;
