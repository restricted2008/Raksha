import React, { useEffect, useRef, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  Animated,
  StatusBar,
} from 'react-native';
import { COLORS } from '../config';
import { storage } from '../utils/storage';

interface SplashScreenProps {
  onFinish: (isFirstLaunch: boolean) => void;
}

const SplashScreen: React.FC<SplashScreenProps> = ({ onFinish }) => {
  const fadeAnim = useRef(new Animated.Value(0)).current;
  const scaleAnim = useRef(new Animated.Value(0.5)).current;
  const [showTagline, setShowTagline] = useState(false);

  useEffect(() => {
    // Start animations
    Animated.parallel([
      Animated.timing(fadeAnim, {
        toValue: 1,
        duration: 800,
        useNativeDriver: true,
      }),
      Animated.spring(scaleAnim, {
        toValue: 1,
        friction: 4,
        tension: 40,
        useNativeDriver: true,
      }),
    ]).start(() => {
      setShowTagline(true);
    });

    // Check if first launch and navigate
    const checkFirstLaunch = async () => {
      await new Promise(resolve => setTimeout(resolve, 2500));
      const hasLaunched = await storage.get<boolean>('@raksha_has_launched');
      if (!hasLaunched) {
        await storage.set('@raksha_has_launched', true);
      }
      onFinish(!hasLaunched);
    };

    checkFirstLaunch();
  }, []);

  return (
    <View style={styles.container}>
      <StatusBar barStyle="light-content" backgroundColor={COLORS.PRIMARY} />
      
      <Animated.View
        style={[
          styles.logoContainer,
          {
            opacity: fadeAnim,
            transform: [{ scale: scaleAnim }],
          },
        ]}
      >
        <Text style={styles.logo}>🛡️</Text>
        <Text style={styles.appName}>RAKSHA</Text>
      </Animated.View>

      {showTagline && (
        <Animated.View style={[styles.taglineContainer, { opacity: fadeAnim }]}>
          <Text style={styles.tagline}>Your Safety, Our Priority</Text>
          <Text style={styles.subtitle}>Women's Safety Platform</Text>
        </Animated.View>
      )}

      <View style={styles.footer}>
        <Text style={styles.footerText}>Protecting Women Across India</Text>
      </View>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.PRIMARY,
    justifyContent: 'center',
    alignItems: 'center',
  },
  logoContainer: {
    alignItems: 'center',
  },
  logo: {
    fontSize: 120,
  },
  appName: {
    fontSize: 48,
    fontWeight: 'bold',
    color: COLORS.WHITE,
    marginTop: 16,
    letterSpacing: 4,
  },
  taglineContainer: {
    alignItems: 'center',
    marginTop: 24,
  },
  tagline: {
    fontSize: 18,
    color: COLORS.WHITE,
    opacity: 0.9,
  },
  subtitle: {
    fontSize: 14,
    color: COLORS.WHITE,
    opacity: 0.7,
    marginTop: 8,
  },
  footer: {
    position: 'absolute',
    bottom: 40,
  },
  footerText: {
    fontSize: 12,
    color: COLORS.WHITE,
    opacity: 0.6,
  },
});

export default SplashScreen;
