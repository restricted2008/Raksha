import React, { useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  Share,
  Linking,
  Alert,
} from 'react-native';
import apiService from '../services/api';
import { COLORS } from '../config';
import { formatDate, formatRelativeTime, getGoogleMapsUrl } from '../utils';

interface IncidentDetails {
  id: string;
  status: string;
  trigger_method: string;
  latitude: number;
  longitude: number;
  accuracy: number | null;
  created_at: string;
  resolved_at: string | null;
  contacts_notified: number;
  evidence_count: number;
  responders: Responder[];
}

interface Responder {
  id: string;
  type: string;
  name: string;
  status: string;
  eta: string | null;
}

const IncidentDetailScreen: React.FC<{ route: any; navigation: any }> = ({ route, navigation }) => {
  const { incidentId } = route.params;
  const [incident, setIncident] = useState<IncidentDetails | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    loadIncident();
    // Poll for updates every 30 seconds for active incidents
    const interval = setInterval(() => {
      if (incident?.status === 'active' || incident?.status === 'responding') {
        loadIncident(true);
      }
    }, 30000);
    return () => clearInterval(interval);
  }, [incidentId]);

  const loadIncident = async (silent = false) => {
    try {
      if (!silent) setLoading(true);
      const response = await apiService.getIncidentStatus(incidentId);
      setIncident(response);
    } catch (error) {
      console.error('Failed to load incident:', error);
      if (!silent) {
        Alert.alert('Error', 'Failed to load incident details');
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const handleShare = async () => {
    if (!incident) return;
    
    const mapsUrl = getGoogleMapsUrl(incident.latitude, incident.longitude);
    const message = `🚨 EMERGENCY ALERT 🚨\n\nI triggered an SOS alert.\n\n📍 Location: ${mapsUrl}\n⏰ Time: ${formatDate(incident.created_at)}\n\nPlease check on me!`;
    
    try {
      await Share.share({
        message,
        title: 'RAKSHA SOS Alert',
      });
    } catch (error) {
      console.error('Share error:', error);
    }
  };

  const handleOpenMaps = () => {
    if (!incident) return;
    const url = getGoogleMapsUrl(incident.latitude, incident.longitude);
    Linking.openURL(url);
  };

  const handleCall112 = () => {
    Linking.openURL('tel:112');
  };

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'active': return COLORS.DANGER;
      case 'responding': return COLORS.WARNING;
      case 'resolved': return COLORS.SUCCESS;
      default: return COLORS.GRAY[500];
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status.toLowerCase()) {
      case 'active': return '🚨';
      case 'responding': return '🚔';
      case 'resolved': return '✅';
      default: return '📋';
    }
  };

  if (loading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color={COLORS.PRIMARY} />
        <Text style={styles.loadingText}>Loading incident...</Text>
      </View>
    );
  }

  if (!incident) {
    return (
      <View style={styles.errorContainer}>
        <Text style={styles.errorIcon}>❌</Text>
        <Text style={styles.errorText}>Incident not found</Text>
        <TouchableOpacity style={styles.backButton} onPress={() => navigation.goBack()}>
          <Text style={styles.backButtonText}>Go Back</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <TouchableOpacity onPress={() => navigation.goBack()}>
          <Text style={styles.backArrow}>←</Text>
        </TouchableOpacity>
        <Text style={styles.headerTitle}>Incident Details</Text>
        <TouchableOpacity onPress={handleShare}>
          <Text style={styles.shareIcon}>📤</Text>
        </TouchableOpacity>
      </View>

      <ScrollView style={styles.content}>
        {/* Status Card */}
        <View style={[styles.statusCard, { borderColor: getStatusColor(incident.status) }]}>
          <Text style={styles.statusIcon}>{getStatusIcon(incident.status)}</Text>
          <View style={styles.statusInfo}>
            <Text style={[styles.statusText, { color: getStatusColor(incident.status) }]}>
              {incident.status.toUpperCase()}
            </Text>
            <Text style={styles.statusTime}>{formatRelativeTime(incident.created_at)}</Text>
          </View>
        </View>

        {/* Quick Actions */}
        {incident.status !== 'resolved' && (
          <View style={styles.quickActions}>
            <TouchableOpacity style={styles.emergencyButton} onPress={handleCall112}>
              <Text style={styles.emergencyButtonText}>📞 Call 112</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.shareButton} onPress={handleShare}>
              <Text style={styles.shareButtonText}>Share Location</Text>
            </TouchableOpacity>
          </View>
        )}

        {/* Location */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>📍 Location</Text>
          <TouchableOpacity style={styles.locationCard} onPress={handleOpenMaps}>
            <Text style={styles.coordinates}>
              {incident.latitude.toFixed(6)}, {incident.longitude.toFixed(6)}
            </Text>
            {incident.accuracy && (
              <Text style={styles.accuracy}>Accuracy: ±{incident.accuracy.toFixed(0)}m</Text>
            )}
            <Text style={styles.mapLink}>Tap to open in Maps →</Text>
          </TouchableOpacity>
        </View>

        {/* Timeline */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>⏱️ Timeline</Text>
          <View style={styles.timeline}>
            <View style={styles.timelineItem}>
              <View style={[styles.timelineDot, { backgroundColor: COLORS.DANGER }]} />
              <View style={styles.timelineContent}>
                <Text style={styles.timelineTitle}>SOS Triggered</Text>
                <Text style={styles.timelineTime}>{formatDate(incident.created_at)}</Text>
                <Text style={styles.timelineDetail}>via {incident.trigger_method}</Text>
              </View>
            </View>
            
            {incident.contacts_notified > 0 && (
              <View style={styles.timelineItem}>
                <View style={[styles.timelineDot, { backgroundColor: COLORS.WARNING }]} />
                <View style={styles.timelineContent}>
                  <Text style={styles.timelineTitle}>Contacts Notified</Text>
                  <Text style={styles.timelineDetail}>
                    {incident.contacts_notified} contact{incident.contacts_notified > 1 ? 's' : ''} alerted
                  </Text>
                </View>
              </View>
            )}

            {incident.resolved_at && (
              <View style={styles.timelineItem}>
                <View style={[styles.timelineDot, { backgroundColor: COLORS.SUCCESS }]} />
                <View style={styles.timelineContent}>
                  <Text style={styles.timelineTitle}>Resolved</Text>
                  <Text style={styles.timelineTime}>{formatDate(incident.resolved_at)}</Text>
                </View>
              </View>
            )}
          </View>
        </View>

        {/* Responders */}
        {incident.responders && incident.responders.length > 0 && (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>🚔 Responders</Text>
            {incident.responders.map((responder) => (
              <View key={responder.id} style={styles.responderCard}>
                <Text style={styles.responderIcon}>
                  {responder.type === 'police' ? '👮' : responder.type === 'ambulance' ? '🚑' : '🆘'}
                </Text>
                <View style={styles.responderInfo}>
                  <Text style={styles.responderName}>{responder.name}</Text>
                  <Text style={styles.responderStatus}>{responder.status}</Text>
                </View>
                {responder.eta && (
                  <Text style={styles.responderETA}>ETA: {responder.eta}</Text>
                )}
              </View>
            ))}
          </View>
        )}

        {/* Evidence */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>📎 Evidence</Text>
          <View style={styles.evidenceCard}>
            <Text style={styles.evidenceCount}>
              {incident.evidence_count} file{incident.evidence_count !== 1 ? 's' : ''} recorded
            </Text>
            <Text style={styles.evidenceNote}>
              Evidence is securely stored on blockchain for legal purposes
            </Text>
          </View>
        </View>

        {/* Incident ID */}
        <View style={styles.incidentIdContainer}>
          <Text style={styles.incidentIdLabel}>Incident ID</Text>
          <Text style={styles.incidentId}>{incident.id}</Text>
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
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: COLORS.GRAY[50],
  },
  loadingText: {
    marginTop: 16,
    color: COLORS.GRAY[600],
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: COLORS.GRAY[50],
  },
  errorIcon: {
    fontSize: 64,
  },
  errorText: {
    fontSize: 18,
    color: COLORS.GRAY[700],
    marginTop: 16,
  },
  backButton: {
    marginTop: 24,
    paddingHorizontal: 24,
    paddingVertical: 12,
    backgroundColor: COLORS.PRIMARY,
    borderRadius: 8,
  },
  backButtonText: {
    color: COLORS.WHITE,
    fontWeight: '600',
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 16,
    backgroundColor: COLORS.WHITE,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.GRAY[200],
  },
  backArrow: {
    fontSize: 24,
    color: COLORS.GRAY[900],
  },
  headerTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: COLORS.GRAY[900],
  },
  shareIcon: {
    fontSize: 20,
  },
  content: {
    flex: 1,
  },
  statusCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: COLORS.WHITE,
    margin: 16,
    padding: 20,
    borderRadius: 16,
    borderLeftWidth: 4,
  },
  statusIcon: {
    fontSize: 48,
    marginRight: 16,
  },
  statusInfo: {
    flex: 1,
  },
  statusText: {
    fontSize: 24,
    fontWeight: 'bold',
  },
  statusTime: {
    fontSize: 14,
    color: COLORS.GRAY[500],
    marginTop: 4,
  },
  quickActions: {
    flexDirection: 'row',
    paddingHorizontal: 16,
    marginBottom: 16,
    gap: 12,
  },
  emergencyButton: {
    flex: 1,
    backgroundColor: COLORS.DANGER,
    padding: 14,
    borderRadius: 12,
    alignItems: 'center',
  },
  emergencyButtonText: {
    color: COLORS.WHITE,
    fontWeight: '600',
    fontSize: 16,
  },
  shareButton: {
    flex: 1,
    backgroundColor: COLORS.GRAY[800],
    padding: 14,
    borderRadius: 12,
    alignItems: 'center',
  },
  shareButtonText: {
    color: COLORS.WHITE,
    fontWeight: '600',
    fontSize: 16,
  },
  section: {
    backgroundColor: COLORS.WHITE,
    marginHorizontal: 16,
    marginBottom: 16,
    padding: 16,
    borderRadius: 12,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: COLORS.GRAY[900],
    marginBottom: 12,
  },
  locationCard: {
    backgroundColor: COLORS.GRAY[50],
    padding: 16,
    borderRadius: 8,
  },
  coordinates: {
    fontSize: 16,
    fontWeight: '500',
    color: COLORS.GRAY[900],
  },
  accuracy: {
    fontSize: 14,
    color: COLORS.GRAY[500],
    marginTop: 4,
  },
  mapLink: {
    fontSize: 14,
    color: COLORS.PRIMARY,
    marginTop: 8,
  },
  timeline: {
    paddingLeft: 8,
  },
  timelineItem: {
    flexDirection: 'row',
    marginBottom: 16,
  },
  timelineDot: {
    width: 12,
    height: 12,
    borderRadius: 6,
    marginTop: 4,
    marginRight: 12,
  },
  timelineContent: {
    flex: 1,
  },
  timelineTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.GRAY[900],
  },
  timelineTime: {
    fontSize: 12,
    color: COLORS.GRAY[500],
    marginTop: 2,
  },
  timelineDetail: {
    fontSize: 12,
    color: COLORS.GRAY[500],
    marginTop: 2,
  },
  responderCard: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: COLORS.GRAY[50],
    padding: 12,
    borderRadius: 8,
    marginBottom: 8,
  },
  responderIcon: {
    fontSize: 24,
    marginRight: 12,
  },
  responderInfo: {
    flex: 1,
  },
  responderName: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.GRAY[900],
  },
  responderStatus: {
    fontSize: 12,
    color: COLORS.GRAY[500],
    textTransform: 'capitalize',
  },
  responderETA: {
    fontSize: 14,
    color: COLORS.PRIMARY,
    fontWeight: '600',
  },
  evidenceCard: {
    backgroundColor: COLORS.GRAY[50],
    padding: 16,
    borderRadius: 8,
  },
  evidenceCount: {
    fontSize: 16,
    fontWeight: '600',
    color: COLORS.GRAY[900],
  },
  evidenceNote: {
    fontSize: 12,
    color: COLORS.GRAY[500],
    marginTop: 4,
  },
  incidentIdContainer: {
    alignItems: 'center',
    padding: 20,
  },
  incidentIdLabel: {
    fontSize: 12,
    color: COLORS.GRAY[500],
  },
  incidentId: {
    fontSize: 12,
    color: COLORS.GRAY[400],
    fontFamily: 'monospace',
    marginTop: 4,
  },
});

export default IncidentDetailScreen;
