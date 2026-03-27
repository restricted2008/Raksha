// RAKSHA SOS - Offline Queue Service
// Handles SOS triggers when device is offline

import AsyncStorage from '@react-native-async-storage/async-storage';
import NetInfo from '@react-native-community/netinfo';
import { APP_CONFIG } from '../config';
import apiService from './api';

interface QueuedEvent {
  id: string;
  type: 'sos' | 'evidence' | 'location_update';
  payload: any;
  timestamp: number;
  retryCount: number;
}

class OfflineQueueService {
  private isOnline: boolean = true;
  private isProcessing: boolean = false;
  private unsubscribe: (() => void) | null = null;

  constructor() {
    this.initNetworkListener();
  }

  /**
   * Initialize network state listener
   */
  private initNetworkListener() {
    this.unsubscribe = NetInfo.addEventListener(state => {
      const wasOffline = !this.isOnline;
      this.isOnline = state.isConnected === true;
      
      // Process queue when coming back online
      if (wasOffline && this.isOnline) {
        console.log('Network restored, processing offline queue...');
        this.processQueue();
      }
    });
  }

  /**
   * Check current network status
   */
  async checkConnection(): Promise<boolean> {
    const state = await NetInfo.fetch();
    this.isOnline = state.isConnected === true;
    return this.isOnline;
  }

  /**
   * Add event to offline queue
   */
  async enqueue(event: Omit<QueuedEvent, 'id' | 'timestamp' | 'retryCount'>): Promise<void> {
    const queue = await this.getQueue();
    
    // Limit queue size
    if (queue.length >= APP_CONFIG.MAX_OFFLINE_EVENTS) {
      queue.shift(); // Remove oldest
    }

    const newEvent: QueuedEvent = {
      ...event,
      id: this.generateId(),
      timestamp: Date.now(),
      retryCount: 0,
    };

    queue.push(newEvent);
    await this.saveQueue(queue);
    console.log('Event queued for offline processing:', newEvent.type);
  }

  /**
   * Process all queued events
   */
  async processQueue(): Promise<void> {
    if (this.isProcessing || !this.isOnline) return;
    
    this.isProcessing = true;
    
    try {
      const queue = await this.getQueue();
      const processed: string[] = [];
      
      for (const event of queue) {
        try {
          await this.processEvent(event);
          processed.push(event.id);
        } catch (error) {
          console.error(`Failed to process queued event ${event.id}:`, error);
          
          // Increment retry count
          event.retryCount++;
          
          // Remove after max retries
          if (event.retryCount >= API_CONFIG.RETRY_ATTEMPTS) {
            processed.push(event.id);
            console.log(`Event ${event.id} exceeded max retries, removing`);
          }
        }
      }

      // Remove processed events
      const remaining = queue.filter(e => !processed.includes(e.id));
      await this.saveQueue(remaining);
      
      console.log(`Processed ${processed.length} queued events, ${remaining.length} remaining`);
    } finally {
      this.isProcessing = false;
    }
  }

  /**
   * Process a single queued event
   */
  private async processEvent(event: QueuedEvent): Promise<void> {
    switch (event.type) {
      case 'sos':
        await apiService.triggerSOS(event.payload);
        break;
      case 'evidence':
        await apiService.uploadEvidence(event.payload.incidentId, event.payload.file);
        break;
      case 'location_update':
        // Handle location update
        break;
      default:
        console.warn(`Unknown event type: ${event.type}`);
    }
  }

  /**
   * Get current queue
   */
  private async getQueue(): Promise<QueuedEvent[]> {
    try {
      const data = await AsyncStorage.getItem(APP_CONFIG.STORAGE_KEYS.OFFLINE_QUEUE);
      return data ? JSON.parse(data) : [];
    } catch (error) {
      console.error('Failed to get offline queue:', error);
      return [];
    }
  }

  /**
   * Save queue to storage
   */
  private async saveQueue(queue: QueuedEvent[]): Promise<void> {
    try {
      await AsyncStorage.setItem(
        APP_CONFIG.STORAGE_KEYS.OFFLINE_QUEUE,
        JSON.stringify(queue)
      );
    } catch (error) {
      console.error('Failed to save offline queue:', error);
    }
  }

  /**
   * Generate unique ID
   */
  private generateId(): string {
    return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }

  /**
   * Get queue length
   */
  async getQueueLength(): Promise<number> {
    const queue = await this.getQueue();
    return queue.length;
  }

  /**
   * Clear the queue
   */
  async clearQueue(): Promise<void> {
    await AsyncStorage.removeItem(APP_CONFIG.STORAGE_KEYS.OFFLINE_QUEUE);
  }

  /**
   * Check if we're online
   */
  get online(): boolean {
    return this.isOnline;
  }

  /**
   * Cleanup
   */
  destroy() {
    if (this.unsubscribe) {
      this.unsubscribe();
      this.unsubscribe = null;
    }
  }
}

export const offlineQueue = new OfflineQueueService();
export default offlineQueue;
