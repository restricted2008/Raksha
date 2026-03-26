import React from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  StatusBar,
  Alert,
} from 'react-native';
import SOSButton from '../components/SOSButton';
import { useSOS } from '../hooks/useSOS';
import { useLocation } from '../hooks/useLocation';
import { useAuth } from '../context/AuthContext';
import { COLORS } from '../config';

const HomeScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { user } = useAuth();
  const { location, error: locationError } = useLocation();
  const {
    isTriggered,
    countdown,
    status,
    incidentId,
    error: sosError,
    triggerSOS,
    cancelSOS,
    resetSOS,
  } = useSOS();

  const handleSOSPress = async () => {
    if (status === 'error') {
      resetSOS();
      return;
    }
    
    if (status === 'sent') {
      navigation.navigate('IncidentDetail', { incidentId });
      resetSOS();
      return;
    }

    try {
      await triggerSOS('button');
      Alert.alert(
        '🚨 SOS Sent!',
        'Your emergency contacts have been notified. Stay safe!',
        [{ text: 'OK' }]
      );
    } catch (error: any) {
      Alert.alert(
        'SOS Failed',
        error.message || 'Failed to send SOS. Please try again.',
        [{ text: 'OK' }]
      );
    }
  };

  const getLocationText = () => {
    if (locationError) return '📍 Location unavailable';
    if (!location) return '📍 Getting location...';
    return `📍 ${location.latitude.toFixed(4)}, ${location.longitude.toFixed(4)}`;
  };

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" backgroundColor={COLORS.WHITE} />
      
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.greeting}>Hello, {user?.name || 'User'}</Text>
          <Text style={styles.locationText}>{getLocationText()}</Text>
        </View>
        <View style={styles.statusBadge}>
          <View style={[styles.statusDot, { backgroundColor: COLORS.SUCCESS }]} />
          <Text style={styles.statusText}>Protected</Text>
        </View>
      </View>

      {/* Main SOS Button */}
      <View style={styles.sosContainer}>
        <SOSButton
          onPress={handleSOSPress}
          isTriggered={isTriggered}
          countdown={countdown}
          status={status}
          onCancel={cancelSOS}
        />
      </View>

      {/* Quick Actions */}
      <View style={styles.quickActions}>
        <Text style={styles.sectionTitle}>Quick Actions</Text>
        <View style={styles.actionRow}>
          <ActionButton
            icon="📞"
            label="Call 112"
            onPress={() => {
              // Linking.openURL('tel:112');
              Alert.alert('Emergency', 'Call 112 for immediate help');
            }}
          />
          <ActionButton
            icon="👥"
            label="Contacts"
            onPress={() => navigation.navigate('Contacts')}
          />
          <ActionButton
            icon="📜"
            label="History"
            onPress={() => navigation.navigate('History')}
          />
          <ActionButton
            icon="⚙️"
            label="Settings"
            onPress={() => navigation.navigate('Settings')}
          />
        </View>
      </View>

      {/* Safety Tips */}
      <View style={styles.tipsContainer}>
        <Text style={styles.tipText}>
          💡 Tip: Shake your phone 3 times to trigger SOS silently
        </Text>
      </View>
    </SafeAreaView>
  );
};

const ActionButton: React.FC<{
  icon: string;
  label: string;
  onPress: () => void;
}> = ({ icon, label, onPress }) => (
  <View style={styles.actionButton}>
    <Text style={styles.actionIcon} onPress={onPress}>{icon}</Text>
    <Text style={styles.actionLabel}>{label}</Text>
  </View>
);

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.GRAY[50],
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 20,
    backgroundColor: COLORS.WHITE,
  },
  greeting: {
    fontSize: 24,
    fontWeight: 'bold',
    color: COLORS.GRAY[900],
  },
  locationText: {
    fontSize: 14,
    color: COLORS.GRAY[500],
    marginTop: 4,
  },
  statusBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: COLORS.GRAY[100],
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 20,
  },
  statusDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 6,
  },
  statusText: {
    fontSize: 14,
    color: COLORS.GRAY[700],
  },
  sosContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingVertical: 40,
  },
  quickActions: {
    backgroundColor: COLORS.WHITE,
    padding: 20,
    marginHorizontal: 16,
    borderRadius: 16,
    marginBottom: 16,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: COLORS.GRAY[900],
    marginBottom: 16,
  },
  actionRow: {
    flexDirection: 'row',
    justifyContent: 'space-around',
  },
  actionButton: {
    alignItems: 'center',
  },
  actionIcon: {
    fontSize: 32,
    marginBottom: 8,
  },
  actionLabel: {
    fontSize: 12,
    color: COLORS.GRAY[600],
  },
  tipsContainer: {
    marginHorizontal: 16,
    marginBottom: 20,
    padding: 16,
    backgroundColor: COLORS.GRAY[100],
    borderRadius: 12,
  },
  tipText: {
    fontSize: 14,
    color: COLORS.GRAY[700],
    textAlign: 'center',
  },
});

export default HomeScreen;
