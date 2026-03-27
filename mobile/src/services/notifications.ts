// RAKSHA SOS - Push Notification Service
import PushNotification, { Importance } from 'react-native-push-notification';
import { Platform } from 'react-native';
import { COLORS } from '../config';

class NotificationService {
  constructor() {
    this.configure();
    this.createChannels();
  }

  /**
   * Configure push notifications
   */
  configure() {
    PushNotification.configure({
      // Called when a remote or local notification is opened or received
      onNotification: function (notification) {
        console.log('NOTIFICATION:', notification);
        
        // Handle notification based on data
        if (notification.data?.type === 'sos_response') {
          // Navigate to incident detail
        } else if (notification.data?.type === 'responder_update') {
          // Show responder status
        }
      },

      // Called when the user fails to register for remote notifications
      onRegistrationError: function (err) {
        console.error('Push notification registration error:', err.message, err);
      },

      // IOS ONLY - permissions to register for
      permissions: {
        alert: true,
        badge: true,
        sound: true,
      },

      // Should the initial notification be popped automatically
      popInitialNotification: true,

      // Request permissions on iOS
      requestPermissions: Platform.OS === 'ios',
    });
  }

  /**
   * Create notification channels (Android)
   */
  createChannels() {
    // SOS Emergency Channel - High priority
    PushNotification.createChannel(
      {
        channelId: 'raksha-sos-emergency',
        channelName: 'Emergency Alerts',
        channelDescription: 'Critical SOS and emergency notifications',
        playSound: true,
        soundName: 'sos_alert.mp3',
        importance: Importance.HIGH,
        vibrate: true,
      },
      (created) => console.log(`Emergency channel created: ${created}`)
    );

    // Responder Updates Channel
    PushNotification.createChannel(
      {
        channelId: 'raksha-responder',
        channelName: 'Responder Updates',
        channelDescription: 'Updates about emergency responders',
        playSound: true,
        importance: Importance.HIGH,
        vibrate: true,
      },
      (created) => console.log(`Responder channel created: ${created}`)
    );

    // General Notifications Channel
    PushNotification.createChannel(
      {
        channelId: 'raksha-general',
        channelName: 'General Notifications',
        channelDescription: 'General app notifications',
        playSound: true,
        importance: Importance.DEFAULT,
        vibrate: true,
      },
      (created) => console.log(`General channel created: ${created}`)
    );
  }

  /**
   * Show local SOS triggered notification
   */
  showSOSTriggered(incidentId: string) {
    PushNotification.localNotification({
      channelId: 'raksha-sos-emergency',
      title: '🚨 SOS TRIGGERED',
      message: 'Emergency alert sent to your contacts. Help is on the way!',
      playSound: true,
      soundName: 'sos_alert.mp3',
      vibrate: true,
      vibration: 1000,
      priority: 'max',
      visibility: 'public',
      importance: 'max',
      largeIcon: '',
      smallIcon: 'ic_notification',
      color: COLORS.DANGER,
      data: {
        type: 'sos_triggered',
        incidentId,
      },
    });
  }

  /**
   * Show responder en route notification
   */
  showResponderEnRoute(responderName: string, eta: string) {
    PushNotification.localNotification({
      channelId: 'raksha-responder',
      title: '🚔 Help is Coming!',
      message: `${responderName} is on the way. ETA: ${eta}`,
      playSound: true,
      vibrate: true,
      priority: 'high',
      importance: 'high',
      color: COLORS.SUCCESS,
      data: {
        type: 'responder_update',
      },
    });
  }

  /**
   * Show incident resolved notification
   */
  showIncidentResolved(incidentId: string) {
    PushNotification.localNotification({
      channelId: 'raksha-general',
      title: '✅ Incident Resolved',
      message: 'Your emergency has been marked as resolved. Stay safe!',
      playSound: true,
      vibrate: true,
      color: COLORS.SUCCESS,
      data: {
        type: 'incident_resolved',
        incidentId,
      },
    });
  }

  /**
   * Show contact notified notification
   */
  showContactsNotified(count: number) {
    PushNotification.localNotification({
      channelId: 'raksha-sos-emergency',
      title: '📱 Contacts Alerted',
      message: `${count} emergency contact${count > 1 ? 's have' : ' has'} been notified of your location.`,
      playSound: true,
      vibrate: true,
      color: COLORS.PRIMARY,
      data: {
        type: 'contacts_notified',
      },
    });
  }

  /**
   * Schedule a reminder notification
   */
  scheduleReminder(title: string, message: string, date: Date) {
    PushNotification.localNotificationSchedule({
      channelId: 'raksha-general',
      title,
      message,
      date,
      playSound: true,
      allowWhileIdle: true,
    });
  }

  /**
   * Cancel all notifications
   */
  cancelAll() {
    PushNotification.cancelAllLocalNotifications();
  }

  /**
   * Get scheduled notifications
   */
  getScheduledNotifications(callback: (notifications: any[]) => void) {
    PushNotification.getScheduledLocalNotifications(callback);
  }

  /**
   * Clear badge count (iOS)
   */
  clearBadge() {
    PushNotification.setApplicationIconBadgeNumber(0);
  }

  /**
   * Set badge count (iOS)
   */
  setBadge(count: number) {
    PushNotification.setApplicationIconBadgeNumber(count);
  }
}

export const notificationService = new NotificationService();
export default notificationService;
