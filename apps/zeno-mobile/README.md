# Zeno Mobile (iOS + Android)

The Expo app for Zeno: one TypeScript codebase for iOS and Android, on the same API as the web app.

## Run locally

```bash
# From repo root
npm install

cd apps/zeno-mobile
cp .env.example .env
# Set EXPO_PUBLIC_API_URL to your API (on a phone, use your LAN IP)

npm run ios       # iOS Simulator (requires Xcode)
npm run android   # Android Emulator (requires Android Studio)
npx expo start    # QR code → Expo Go on physical device
```

## Auth

- Email/password sign-in and sign-up
- **Google Sign-In** — set `EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID` (+ iOS/Android client IDs). Backend must allow same IDs via `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_IDS`.
- **Sign in with Apple** (iOS only) — configure `APPLE_*` env vars.

## Tabs

| Tab | Features |
|-----|----------|
| Scan | Camera / library → read by the model → view expense |
| Books | The month: status, totals, and every question Zeno needs answered — receipts from the camera, categories, deposits, explanations. Free users see the Books pitch |
| Expenses | List, pull-to-refresh, tap for detail |
| Tax | The set-aside in the customer's own tax year, scheme and currency; deadlines; GST; deposits to classify |
| Settings | Profile, plan (with pilot and currency), business profile link, sign out |

The Books and Tax screens use the same endpoints as the web console, so a
customer sees one truth wherever they look.

## Store builds (EAS)

```bash
npm install -g eas-cli
eas login
eas build:configure   # once — set projectId in app.json extra.eas
eas build -p ios --profile production
eas submit -p ios
```

See `eas.json` and fill Apple IDs before submit.

## Design

- Fonts: Bricolage Grotesque, Hanken Grotesk, JetBrains Mono (same as web)
- Accent: `#0E8C80`
- Shared tokens: `@zeno/design-tokens`
- Shared API: `@zeno/api-client`

## Bundle IDs

`com.example.zeno` is a placeholder. Change it in `app.json` to your own before building for the stores.
