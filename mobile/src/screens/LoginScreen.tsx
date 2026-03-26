import React, { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  SafeAreaView,
  KeyboardAvoidingView,
  Platform,
  Alert,
  ActivityIndicator,
} from 'react-native';
import { useAuth } from '../context/AuthContext';
import { COLORS } from '../config';

type Step = 'phone' | 'otp' | 'register';

const LoginScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { login, register } = useAuth();
  const [step, setStep] = useState<Step>('phone');
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(false);
  const [isNewUser, setIsNewUser] = useState(false);

  const formatPhone = (text: string) => {
    // Remove all non-digits
    const cleaned = text.replace(/\D/g, '');
    // Add +91 prefix if needed
    if (cleaned.length === 10) {
      return `+91${cleaned}`;
    }
    return cleaned.startsWith('91') ? `+${cleaned}` : cleaned;
  };

  const handleSendOTP = async () => {
    const formattedPhone = formatPhone(phone);
    if (formattedPhone.length < 12) {
      Alert.alert('Invalid Phone', 'Please enter a valid 10-digit phone number');
      return;
    }

    setLoading(true);
    try {
      // Try to register first (will fail if user exists, but that's okay)
      try {
        await register(name || 'User', formattedPhone);
        setIsNewUser(true);
        setStep('register');
      } catch (error: any) {
        if (error.response?.status === 409) {
          // User exists, proceed to OTP
          setIsNewUser(false);
          setStep('otp');
        } else {
          throw error;
        }
      }
      
      Alert.alert('OTP Sent', `A verification code has been sent to ${formattedPhone}`);
    } catch (error: any) {
      Alert.alert('Error', error.response?.data?.error || 'Failed to send OTP');
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async () => {
    if (!name.trim()) {
      Alert.alert('Name Required', 'Please enter your name');
      return;
    }

    setLoading(true);
    try {
      const formattedPhone = formatPhone(phone);
      await register(name.trim(), formattedPhone);
      setStep('otp');
      Alert.alert('Registered', 'Please enter the OTP sent to your phone');
    } catch (error: any) {
      Alert.alert('Error', error.response?.data?.error || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOTP = async () => {
    if (otp.length < 4) {
      Alert.alert('Invalid OTP', 'Please enter the complete OTP');
      return;
    }

    setLoading(true);
    try {
      const formattedPhone = formatPhone(phone);
      await login(formattedPhone, otp);
      // Navigation will happen automatically via AuthContext
    } catch (error: any) {
      Alert.alert('Error', error.response?.data?.error || 'Invalid OTP');
    } finally {
      setLoading(false);
    }
  };

  const renderPhoneStep = () => (
    <>
      <Text style={styles.title}>Welcome to RAKSHA</Text>
      <Text style={styles.subtitle}>Enter your phone number to continue</Text>
      
      <View style={styles.inputContainer}>
        <Text style={styles.prefix}>+91</Text>
        <TextInput
          style={styles.phoneInput}
          placeholder="Enter 10-digit number"
          placeholderTextColor={COLORS.GRAY[400]}
          keyboardType="phone-pad"
          maxLength={10}
          value={phone}
          onChangeText={setPhone}
        />
      </View>

      <TouchableOpacity
        style={[styles.button, loading && styles.buttonDisabled]}
        onPress={handleSendOTP}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color={COLORS.WHITE} />
        ) : (
          <Text style={styles.buttonText}>Continue</Text>
        )}
      </TouchableOpacity>
    </>
  );

  const renderRegisterStep = () => (
    <>
      <Text style={styles.title}>Create Account</Text>
      <Text style={styles.subtitle}>Enter your name to complete registration</Text>
      
      <TextInput
        style={styles.input}
        placeholder="Your Name"
        placeholderTextColor={COLORS.GRAY[400]}
        value={name}
        onChangeText={setName}
        autoCapitalize="words"
      />

      <TouchableOpacity
        style={[styles.button, loading && styles.buttonDisabled]}
        onPress={handleRegister}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color={COLORS.WHITE} />
        ) : (
          <Text style={styles.buttonText}>Register</Text>
        )}
      </TouchableOpacity>

      <TouchableOpacity onPress={() => setStep('phone')}>
        <Text style={styles.linkText}>← Change Phone Number</Text>
      </TouchableOpacity>
    </>
  );

  const renderOTPStep = () => (
    <>
      <Text style={styles.title}>Verify OTP</Text>
      <Text style={styles.subtitle}>
        Enter the code sent to +91{phone}
      </Text>
      
      <TextInput
        style={styles.otpInput}
        placeholder="Enter OTP"
        placeholderTextColor={COLORS.GRAY[400]}
        keyboardType="number-pad"
        maxLength={6}
        value={otp}
        onChangeText={setOtp}
      />

      <TouchableOpacity
        style={[styles.button, loading && styles.buttonDisabled]}
        onPress={handleVerifyOTP}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color={COLORS.WHITE} />
        ) : (
          <Text style={styles.buttonText}>Verify</Text>
        )}
      </TouchableOpacity>

      <TouchableOpacity onPress={handleSendOTP}>
        <Text style={styles.linkText}>Resend OTP</Text>
      </TouchableOpacity>

      <TouchableOpacity onPress={() => setStep('phone')}>
        <Text style={styles.linkText}>← Change Phone Number</Text>
      </TouchableOpacity>
    </>
  );

  return (
    <SafeAreaView style={styles.container}>
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        style={styles.content}
      >
        <View style={styles.logoContainer}>
          <Text style={styles.logo}>🛡️</Text>
          <Text style={styles.appName}>RAKSHA</Text>
        </View>

        <View style={styles.formContainer}>
          {step === 'phone' && renderPhoneStep()}
          {step === 'register' && renderRegisterStep()}
          {step === 'otp' && renderOTPStep()}
        </View>

        <Text style={styles.footerText}>
          By continuing, you agree to our Terms of Service and Privacy Policy
        </Text>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.WHITE,
  },
  content: {
    flex: 1,
    padding: 24,
  },
  logoContainer: {
    alignItems: 'center',
    marginTop: 40,
    marginBottom: 40,
  },
  logo: {
    fontSize: 80,
  },
  appName: {
    fontSize: 32,
    fontWeight: 'bold',
    color: COLORS.PRIMARY,
    marginTop: 10,
  },
  formContainer: {
    flex: 1,
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: COLORS.GRAY[900],
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 16,
    color: COLORS.GRAY[600],
    marginBottom: 32,
  },
  inputContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: COLORS.GRAY[300],
    borderRadius: 12,
    marginBottom: 20,
  },
  prefix: {
    paddingHorizontal: 16,
    fontSize: 18,
    color: COLORS.GRAY[700],
    borderRightWidth: 1,
    borderRightColor: COLORS.GRAY[300],
  },
  phoneInput: {
    flex: 1,
    padding: 16,
    fontSize: 18,
    color: COLORS.GRAY[900],
  },
  input: {
    borderWidth: 1,
    borderColor: COLORS.GRAY[300],
    borderRadius: 12,
    padding: 16,
    fontSize: 18,
    color: COLORS.GRAY[900],
    marginBottom: 20,
  },
  otpInput: {
    borderWidth: 1,
    borderColor: COLORS.GRAY[300],
    borderRadius: 12,
    padding: 16,
    fontSize: 24,
    color: COLORS.GRAY[900],
    marginBottom: 20,
    textAlign: 'center',
    letterSpacing: 8,
  },
  button: {
    backgroundColor: COLORS.PRIMARY,
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
    marginBottom: 16,
  },
  buttonDisabled: {
    backgroundColor: COLORS.GRAY[400],
  },
  buttonText: {
    color: COLORS.WHITE,
    fontSize: 18,
    fontWeight: '600',
  },
  linkText: {
    color: COLORS.PRIMARY,
    fontSize: 16,
    textAlign: 'center',
    marginTop: 8,
  },
  footerText: {
    textAlign: 'center',
    color: COLORS.GRAY[500],
    fontSize: 12,
    marginBottom: 20,
  },
});

export default LoginScreen;
