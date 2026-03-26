import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  FlatList,
  TouchableOpacity,
  ActivityIndicator,
  RefreshControl,
} from 'react-native';
import apiService from '../services/api';
import { COLORS } from '../config';

interface Incident {
  id: string;
  status: string;
  trigger_method: string;
  latitude: number;
  longitude: number;
  created_at: string;
  resolved_at: string | null;
}

const HistoryScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);

  useEffect(() => {
    loadIncidents();
  }, []);

  const loadIncidents = async (pageNum: number = 1, refresh: boolean = false) => {
    try {
      if (refresh) setRefreshing(true);
      else if (pageNum === 1) setLoading(true);

      const response = await apiService.getMyIncidents(pageNum);
      
      if (refresh || pageNum === 1) {
        setIncidents(response.items || []);
      } else {
        setIncidents(prev => [...prev, ...(response.items || [])]);
      }
      
      setHasMore(response.has_next);
      setPage(pageNum);
    } catch (error) {
      console.error('Failed to load incidents:', error);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const handleRefresh = () => {
    loadIncidents(1, true);
  };

  const handleLoadMore = () => {
    if (hasMore && !loading) {
      loadIncidents(page + 1);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'active':
        return COLORS.DANGER;
      case 'responding':
        return COLORS.WARNING;
      case 'resolved':
        return COLORS.SUCCESS;
      default:
        return COLORS.GRAY[500];
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status.toLowerCase()) {
      case 'active':
        return '🚨';
      case 'responding':
        return '🚔';
      case 'resolved':
        return '✅';
      default:
        return '📋';
    }
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const renderIncident = ({ item }: { item: Incident }) => (
    <TouchableOpacity
      style={styles.incidentCard}
      onPress={() => navigation.navigate('IncidentDetail', { incidentId: item.id })}
    >
      <View style={styles.incidentHeader}>
        <Text style={styles.incidentIcon}>{getStatusIcon(item.status)}</Text>
        <View style={styles.incidentInfo}>
          <Text style={styles.incidentDate}>{formatDate(item.created_at)}</Text>
          <Text style={styles.triggerMethod}>via {item.trigger_method}</Text>
        </View>
        <View style={[styles.statusBadge, { backgroundColor: getStatusColor(item.status) }]}>
          <Text style={styles.statusText}>{item.status}</Text>
        </View>
      </View>
      
      <View style={styles.locationRow}>
        <Text style={styles.locationIcon}>📍</Text>
        <Text style={styles.locationText}>
          {item.latitude?.toFixed(4)}, {item.longitude?.toFixed(4)}
        </Text>
      </View>

      {item.resolved_at && (
        <Text style={styles.resolvedText}>
          Resolved: {formatDate(item.resolved_at)}
        </Text>
      )}
    </TouchableOpacity>
  );

  if (loading && incidents.length === 0) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color={COLORS.PRIMARY} />
      </View>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Incident History</Text>
        <Text style={styles.subtitle}>
          {incidents.length} incident{incidents.length !== 1 ? 's' : ''} recorded
        </Text>
      </View>

      <FlatList
        data={incidents}
        renderItem={renderIncident}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.listContent}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={handleRefresh}
            colors={[COLORS.PRIMARY]}
          />
        }
        onEndReached={handleLoadMore}
        onEndReachedThreshold={0.5}
        ListFooterComponent={
          hasMore && !loading ? (
            <ActivityIndicator style={styles.footerLoader} color={COLORS.PRIMARY} />
          ) : null
        }
        ListEmptyComponent={
          <View style={styles.emptyState}>
            <Text style={styles.emptyIcon}>📋</Text>
            <Text style={styles.emptyText}>No incidents yet</Text>
            <Text style={styles.emptySubtext}>
              Your SOS history will appear here
            </Text>
          </View>
        }
      />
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
  },
  header: {
    padding: 20,
    backgroundColor: COLORS.WHITE,
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: COLORS.GRAY[900],
  },
  subtitle: {
    fontSize: 14,
    color: COLORS.GRAY[500],
    marginTop: 4,
  },
  listContent: {
    padding: 16,
  },
  incidentCard: {
    backgroundColor: COLORS.WHITE,
    padding: 16,
    borderRadius: 12,
    marginBottom: 12,
  },
  incidentHeader: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  incidentIcon: {
    fontSize: 24,
    marginRight: 12,
  },
  incidentInfo: {
    flex: 1,
  },
  incidentDate: {
    fontSize: 16,
    fontWeight: '600',
    color: COLORS.GRAY[900],
  },
  triggerMethod: {
    fontSize: 12,
    color: COLORS.GRAY[500],
    marginTop: 2,
    textTransform: 'capitalize',
  },
  statusBadge: {
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: 12,
  },
  statusText: {
    color: COLORS.WHITE,
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'capitalize',
  },
  locationRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 12,
    paddingTop: 12,
    borderTopWidth: 1,
    borderTopColor: COLORS.GRAY[100],
  },
  locationIcon: {
    fontSize: 14,
    marginRight: 8,
  },
  locationText: {
    fontSize: 14,
    color: COLORS.GRAY[600],
  },
  resolvedText: {
    fontSize: 12,
    color: COLORS.SUCCESS,
    marginTop: 8,
  },
  emptyState: {
    alignItems: 'center',
    paddingVertical: 60,
  },
  emptyIcon: {
    fontSize: 64,
    marginBottom: 16,
  },
  emptyText: {
    fontSize: 18,
    fontWeight: '600',
    color: COLORS.GRAY[700],
  },
  emptySubtext: {
    fontSize: 14,
    color: COLORS.GRAY[500],
    marginTop: 8,
  },
  footerLoader: {
    marginVertical: 20,
  },
});

export default HistoryScreen;
