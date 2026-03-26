import React from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  ScrollView,
  TouchableOpacity,
  Switch,
  Alert,
} from 'react-native';
import { useAuth } from '../context/AuthContext';
import { COLORS, APP_CONFIG } from '../config';

const SettingsScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { user, logout } = useAuth();
  const [shakeEnabled, setShakeEnabled] = React.useState(true);
  const [soundEnabled, setSoundEnabled] = React.useState(true);
  const [autoRecord, setAutoRecord] = React.useState(true);

  const handleLogout = () => {
    Alert.alert(
      'Logout',
      'Are you sure you want to logout?',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Logout',
          style: 'destructive',
          onPress: async () => {
            await logout();
          },
        },
      ]
    );
  };

  const handleDeleteAccount = () => {
    Alert.alert(
      'Delete Account',
      'This will permanently delete your account and all data. This action cannot be undone.',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete',
          style: 'destructive',
          onPress: () => {
            // Implement account deletion
            Alert.alert('Contact Support', 'Please contact support@raksha-sos.org to delete your account');
          },
        },
      ]
    );
  };

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView>
        {/* Profile Section */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Profile</Text>
          <View style={styles.profileCard}>
            <View style={styles.avatar}>
              <Text style={styles.avatarText}>
                {user?.name?.charAt(0).toUpperCase() || 'U'}
              </Text>
            </View>
            <View style={styles.profileInfo}>
              <Text style={styles.profileName}>{user?.name || 'User'}</Text>
              <Text style={styles.profilePhone}>{user?.phone}</Text>
            </View>
            <TouchableOpacity style={styles.editButton}>
              <Text style={styles.editButtonText}>Edit</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* SOS Settings */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>SOS Settings</Text>
          
          <View style={styles.settingRow}>
            <View style={styles.settingInfo}>
              <Text style={styles.settingLabel}>Shake to SOS</Text>
              <Text style={styles.settingDescription}>
                Trigger SOS by shaking your phone
              </Text>
            </View>
            <Switch
              value={shakeEnabled}
              onValueChange={setShakeEnabled}
              trackColor={{ false: COLORS.GRAY[300], true: COLORS.PRIMARY }}
              thumbColor={COLORS.WHITE}
            />
          </View>

          <View style={styles.settingRow}>
            <View style={styles.settingInfo}>
              <Text style={styles.settingLabel}>Sound Alert</Text>
              <Text style={styles.settingDescription}>
                Play loud siren when SOS is triggered
              </Text>
            </View>
            <Switch
              value={soundEnabled}
              onValueChange={setSoundEnabled}
              trackColor={{ false: COLORS.GRAY[300], true: COLORS.PRIMARY }}
              thumbColor={COLORS.WHITE}
            />
          </View>

          <View style={styles.settingRow}>
            <View style={styles.settingInfo}>
              <Text style={styles.settingLabel}>Auto Record</Text>
              <Text style={styles.settingDescription}>
                Automatically record audio during SOS
              </Text>
            </View>
            <Switch
              value={autoRecord}
              onValueChange={setAutoRecord}
              trackColor={{ false: COLORS.GRAY[300], true: COLORS.PRIMARY }}
              thumbColor={COLORS.WHITE}
            />
          </View>

          <View style={styles.settingRow}>
            <View style={styles.settingInfo}>
              <Text style={styles.settingLabel}>Countdown Duration</Text>
              <Text style={styles.settingDescription}>
                {APP_CONFIG.SOS_COUNTDOWN_SECONDS} seconds before sending SOS
              </Text>
            </View>
            <Text style={styles.settingValue}>
              {APP_CONFIG.SOS_COUNTDOWN_SECONDS}s
            </Text>
          </View>
        </View>

        {/* Emergency Numbers */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Emergency Numbers</Text>
          
          <TouchableOpacity style={styles.emergencyRow}>
            <Text style={styles.emergencyIcon}>🚔</Text>
            <View style={styles.emergencyInfo}>
              <Text style={styles.emergencyLabel}>Police</Text>
              <Text style={styles.emergencyNumber}>100</Text>
            </View>
          </TouchableOpacity>

          <TouchableOpacity style={styles.emergencyRow}>
            <Text style={styles.emergencyIcon}>🚑</Text>
            <View style={styles.emergencyInfo}>
              <Text style={styles.emergencyLabel}>Ambulance</Text>
              <Text style={styles.emergencyNumber}>108</Text>
            </View>
          </TouchableOpacity>

          <TouchableOpacity style={styles.emergencyRow}>
            <Text style={styles.emergencyIcon}>👩</Text>
            <View style={styles.emergencyInfo}>
              <Text style={styles.emergencyLabel}>Women Helpline</Text>
              <Text style={styles.emergencyNumber}>181</Text>
            </View>
          </TouchableOpacity>

          <TouchableOpacity style={styles.emergencyRow}>
            <Text style={styles.emergencyIcon}>📞</Text>
            <View style={styles.emergencyInfo}>
              <Text style={styles.emergencyLabel}>Emergency</Text>
              <Text style={styles.emergencyNumber}>112</Text>
            </View>
          </TouchableOpacity>
        </View>

        {/* About */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>About</Text>
          
          <TouchableOpacity style={styles.menuRow}>
            <Text style={styles.menuLabel}>Privacy Policy</Text>
            <Text style={styles.menuArrow}>›</Text>
          </TouchableOpacity>

          <TouchableOpacity style={styles.menuRow}>
            <Text style={styles.menuLabel}>Terms of Service</Text>
            <Text style={styles.menuArrow}>›</Text>
          </TouchableOpacity>

          <TouchableOpacity style={styles.menuRow}>
            <Text style={styles.menuLabel}>Help & Support</Text>
            <Text style={styles.menuArrow}>›</Text>
          </TouchableOpacity>

          <View style={styles.versionRow}>
            <Text style={styles.versionLabel}>Version</Text>
            <Text style={styles.versionText}>{APP_CONFIG.VERSION}</Text>
          </View>
        </View>

        {/* Danger Zone */}
        <View style={styles.section}>
          <Text style={[styles.sectionTitle, { color: COLORS.DANGER }]}>
            Danger Zone
          </Text>
          
          <TouchableOpacity
            style={styles.logoutButton}
            onPress={handleLogout}
          >
            <Text style={styles.logoutText}>Logout</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={styles.deleteButton}
            onPress={handleDeleteAccount}
          >
            <Text style={styles.deleteText}>Delete Account</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.footer}>
          <Text style={styles.footerText}>🛡️ RAKSHA</Text>
          <Text style={styles.footerSubtext}>Women's Safety Platform</Text>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.GRAY[50],
  },
  section: {
    backgroundColor: COLORS.WHITE,
    marginTop: 16,
    paddingVertical: 8,
  },
  sectionTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.GRAY[500],
    paddingHorizontal: 16,
    paddingVertical: 8,
    textTransform: 'uppercase',
  },
  profileCard: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 16,
  },
  avatar: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: COLORS.PRIMARY,
    justifyContent: 'center',
    alignItems: 'center',
  },
  avatarText: {
    color: COLORS.WHITE,
    fontSize: 24,
    fontWeight: 'bold',
  },
  profileInfo: {
    flex: 1,
    marginLeft: 16,
  },
  profileName: {
    fontSize: 18,
    fontWeight: '600',
    color: COLORS.GRAY[900],
  },
  profilePhone: {
    fontSize: 14,
    color: COLORS.GRAY[500],
    marginTop: 2,
  },
  editButton: {
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 8,
    backgroundColor: COLORS.GRAY[100],
  },
  editButtonText: {
    color: COLORS.PRIMARY,
    fontWeight: '600',
  },
  settingRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.GRAY[100],
  },
  settingInfo: {
    flex: 1,
    marginRight: 16,
  },
  settingLabel: {
    fontSize: 16,
    color: COLORS.GRAY[900],
  },
  settingDescription: {
    fontSize: 12,
    color: COLORS.GRAY[500],
    marginTop: 2,
  },
  settingValue: {
    fontSize: 16,
    color: COLORS.GRAY[500],
  },
  emergencyRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.GRAY[100],
  },
  emergencyIcon: {
    fontSize: 24,
    marginRight: 16,
  },
  emergencyInfo: {
    flex: 1,
  },
  emergencyLabel: {
    fontSize: 16,
    color: COLORS.GRAY[900],
  },
  emergencyNumber: {
    fontSize: 14,
    color: COLORS.PRIMARY,
    fontWeight: '600',
  },
  menuRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.GRAY[100],
  },
  menuLabel: {
    fontSize: 16,
    color: COLORS.GRAY[900],
  },
  menuArrow: {
    fontSize: 20,
    color: COLORS.GRAY[400],
  },
  versionRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 14,
  },
  versionLabel: {
    fontSize: 16,
    color: COLORS.GRAY[900],
  },
  versionText: {
    fontSize: 16,
    color: COLORS.GRAY[500],
  },
  logoutButton: {
    marginHorizontal: 16,
    marginVertical: 8,
    padding: 14,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: COLORS.DANGER,
    alignItems: 'center',
  },
  logoutText: {
    color: COLORS.DANGER,
    fontSize: 16,
    fontWeight: '600',
  },
  deleteButton: {
    marginHorizontal: 16,
    marginBottom: 8,
    padding: 14,
    borderRadius: 12,
    backgroundColor: COLORS.DANGER,
    alignItems: 'center',
  },
  deleteText: {
    color: COLORS.WHITE,
    fontSize: 16,
    fontWeight: '600',
  },
  footer: {
    alignItems: 'center',
    paddingVertical: 32,
  },
  footerText: {
    fontSize: 20,
    fontWeight: 'bold',
    color: COLORS.PRIMARY,
  },
  footerSubtext: {
    fontSize: 12,
    color: COLORS.GRAY[500],
    marginTop: 4,
  },
});

export default SettingsScreen;
