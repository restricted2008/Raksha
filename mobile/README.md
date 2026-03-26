# 📱 RAKSHA SOS Mobile App

Cross-platform mobile app for iOS and Android built with React Native.

## Features

- 🚨 **One-tap SOS** - Big red button for instant emergency alerts
- 📍 **Live Location** - Automatic GPS tracking during emergencies
- 📳 **Shake to SOS** - Trigger alert by shaking phone 3 times
- 👥 **Emergency Contacts** - Manage trusted contacts who get notified
- 🎤 **Audio Recording** - Automatic evidence recording during SOS
- 📜 **Incident History** - View past incidents and their status
- 🔐 **OTP Authentication** - Secure phone-based login

## Prerequisites

- Node.js 18+
- npm or yarn
- React Native CLI
- Android Studio (for Android)
- Xcode (for iOS, macOS only)

## Setup

### 1. Install Dependencies

```bash
cd mobile
npm install
```

### 2. Configure API URL

Edit `src/config.ts`:

```typescript
export const API_CONFIG = {
  BASE_URL: __DEV__ 
    ? 'http://YOUR_LOCAL_IP:5000'  // Development
    : 'https://api.raksha-sos.org', // Production
  // ...
};
```

### 3. iOS Setup (macOS only)

```bash
cd ios
pod install
cd ..
```

### 4. Android Setup

Ensure Android SDK is installed and `ANDROID_HOME` is set.

## Running the App

### Android

```bash
# Start Metro bundler
npm start

# In another terminal, run on Android
npm run android
```

### iOS (macOS only)

```bash
# Start Metro bundler
npm start

# In another terminal, run on iOS
npm run ios
```

## Building for Production

### Android APK

```bash
cd android
./gradlew assembleRelease
```

APK location: `android/app/build/outputs/apk/release/app-release.apk`

### Android App Bundle (for Play Store)

```bash
cd android
./gradlew bundleRelease
```

### iOS (requires Apple Developer account)

1. Open `ios/RakshaSOS.xcworkspace` in Xcode
2. Select your team in Signing & Capabilities
3. Product → Archive
4. Distribute to App Store

## App Structure

```
mobile/
├── src/
│   ├── components/       # Reusable UI components
│   │   └── SOSButton.tsx # Main SOS button with animation
│   ├── screens/          # App screens
│   │   ├── LoginScreen.tsx
│   │   ├── HomeScreen.tsx
│   │   ├── ContactsScreen.tsx
│   │   ├── HistoryScreen.tsx
│   │   └── SettingsScreen.tsx
│   ├── services/         # API and external services
│   │   └── api.ts        # Backend API client
│   ├── hooks/            # Custom React hooks
│   │   ├── useLocation.ts
│   │   └── useSOS.ts
│   ├── context/          # React Context providers
│   │   └── AuthContext.tsx
│   ├── navigation/       # Navigation configuration
│   │   └── AppNavigator.tsx
│   ├── utils/            # Utility functions
│   └── config.ts         # App configuration
├── android/              # Android native code
├── ios/                  # iOS native code
├── App.tsx               # Root component
├── index.js              # Entry point
└── package.json
```

## Permissions Required

### Android (`android/app/src/main/AndroidManifest.xml`)

```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission android:name="android.permission.ACCESS_BACKGROUND_LOCATION" />
<uses-permission android:name="android.permission.RECORD_AUDIO" />
<uses-permission android:name="android.permission.VIBRATE" />
<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />
```

### iOS (`ios/RakshaSOS/Info.plist`)

```xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>RAKSHA needs your location to send help during emergencies</string>
<key>NSLocationAlwaysAndWhenInUseUsageDescription</key>
<string>RAKSHA needs background location to track you during emergencies</string>
<key>NSMicrophoneUsageDescription</key>
<string>RAKSHA needs microphone access to record audio evidence</string>
```

## SOS Trigger Methods

| Method | How to Trigger |
|--------|----------------|
| Button | Tap and hold the red SOS button |
| Shake | Shake phone 3 times quickly |
| Power Button | Press power button 5 times (Android) |
| Widget | Tap home screen widget |

## Customization

### Colors

Edit `src/config.ts`:

```typescript
export const COLORS = {
  PRIMARY: '#DC2626',    // Main red color
  PRIMARY_DARK: '#B91C1C',
  SUCCESS: '#10B981',
  // ...
};
```

### SOS Settings

```typescript
export const APP_CONFIG = {
  SOS_COUNTDOWN_SECONDS: 5,      // Countdown before sending
  SOS_AUDIO_RECORD_SECONDS: 60,  // Audio recording duration
  LOCATION_UPDATE_INTERVAL: 10000, // Location update interval
  // ...
};
```

## Testing

```bash
npm test
```

## Troubleshooting

### Metro bundler issues
```bash
npm start -- --reset-cache
```

### Android build issues
```bash
cd android
./gradlew clean
cd ..
npm run android
```

### iOS build issues
```bash
cd ios
pod deintegrate
pod install
cd ..
npm run ios
```

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/my-feature`
3. Commit changes: `git commit -m 'Add feature'`
4. Push: `git push origin feature/my-feature`
5. Submit PR

## License

MIT License - See LICENSE file
