import React from 'react';
import {
  TouchableOpacity,
  Text,
  StyleSheet,
  Animated,
  View,
  Dimensions,
} from 'react-native';
import { COLORS } from '../config';

const { width } = Dimensions.get('window');
const BUTTON_SIZE = width * 0.6;

interface SOSButtonProps {
  onPress: () => void;
  isTriggered: boolean;
  countdown: number;
  status: 'idle' | 'countdown' | 'sending' | 'sent' | 'error';
  onCancel?: () => void;
}

const SOSButton: React.FC<SOSButtonProps> = ({
  onPress,
  isTriggered,
  countdown,
  status,
  onCancel,
}) => {
  const pulseAnim = React.useRef(new Animated.Value(1)).current;

  React.useEffect(() => {
    if (status === 'idle') {
      // Pulse animation when idle
      Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, {
            toValue: 1.05,
            duration: 1000,
            useNativeDriver: true,
          }),
          Animated.timing(pulseAnim, {
            toValue: 1,
            duration: 1000,
            useNativeDriver: true,
          }),
        ])
      ).start();
    } else {
      pulseAnim.setValue(1);
    }
  }, [status, pulseAnim]);

  const getButtonStyle = () => {
    switch (status) {
      case 'countdown':
        return styles.buttonCountdown;
      case 'sending':
        return styles.buttonSending;
      case 'sent':
        return styles.buttonSent;
      case 'error':
        return styles.buttonError;
      default:
        return styles.buttonIdle;
    }
  };

  const getButtonText = () => {
    switch (status) {
      case 'countdown':
        return countdown.toString();
      case 'sending':
        return 'SENDING...';
      case 'sent':
        return '✓ SENT';
      case 'error':
        return 'RETRY';
      default:
        return 'SOS';
    }
  };

  const getSubText = () => {
    switch (status) {
      case 'countdown':
        return 'Tap to cancel';
      case 'sending':
        return 'Alerting contacts...';
      case 'sent':
        return 'Help is on the way';
      case 'error':
        return 'Tap to try again';
      default:
        return 'Press and hold for emergency';
    }
  };

  return (
    <View style={styles.container}>
      <Animated.View
        style={[
          styles.pulseRing,
          status === 'idle' && { transform: [{ scale: pulseAnim }] },
        ]}
      />
      <TouchableOpacity
        style={[styles.button, getButtonStyle()]}
        onPress={status === 'countdown' ? onCancel : onPress}
        onLongPress={status === 'idle' ? onPress : undefined}
        delayLongPress={500}
        activeOpacity={0.8}
      >
        <Text style={styles.buttonText}>{getButtonText()}</Text>
      </TouchableOpacity>
      <Text style={styles.subText}>{getSubText()}</Text>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  pulseRing: {
    position: 'absolute',
    width: BUTTON_SIZE + 30,
    height: BUTTON_SIZE + 30,
    borderRadius: (BUTTON_SIZE + 30) / 2,
    backgroundColor: COLORS.PRIMARY,
    opacity: 0.2,
  },
  button: {
    width: BUTTON_SIZE,
    height: BUTTON_SIZE,
    borderRadius: BUTTON_SIZE / 2,
    alignItems: 'center',
    justifyContent: 'center',
    elevation: 10,
    shadowColor: COLORS.BLACK,
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.3,
    shadowRadius: 10,
  },
  buttonIdle: {
    backgroundColor: COLORS.PRIMARY,
  },
  buttonCountdown: {
    backgroundColor: COLORS.WARNING,
  },
  buttonSending: {
    backgroundColor: COLORS.GRAY[500],
  },
  buttonSent: {
    backgroundColor: COLORS.SUCCESS,
  },
  buttonError: {
    backgroundColor: COLORS.DANGER,
  },
  buttonText: {
    color: COLORS.WHITE,
    fontSize: 48,
    fontWeight: 'bold',
  },
  subText: {
    marginTop: 20,
    color: COLORS.GRAY[600],
    fontSize: 16,
    textAlign: 'center',
  },
});

export default SOSButton;
