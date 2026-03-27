import React, { useEffect } from 'react';
import { StatusBar, LogBox, Platform } from 'react-native';
import { AuthProvider } from './src/context/AuthContext';
import AppNavigator from './src/navigation/AppNavigator';
import { COLORS } from './src/config';
import { requestEssentialPermissions } from './src/utils/permissions';
import { notificationService } from './src/services/notifications';
import { offlineQueue } from './src/services/offline';

// Ignore specific warnings in development
LogBox.ignoreLogs([
  'Non-serializable values were found in the navigation state',
  'ViewPropTypes will be removed',
]);

const App: React.FC = () => {
  useEffect(() => {
    // Request essential permissions on app start
    const initApp = async () => {
      await requestEssentialPermissions();
      
      // Process any queued offline events
      await offlineQueue.processQueue();
    };

    initApp();

    // Cleanup on unmount
    return () => {
      offlineQueue.destroy();
    };
  }, []);

  return (
    <AuthProvider>
      <StatusBar
        barStyle="dark-content"
        backgroundColor={COLORS.WHITE}
        translucent={Platform.OS === 'android'}
      />
      <AppNavigator />
    </AuthProvider>
  );
};

export default App;
