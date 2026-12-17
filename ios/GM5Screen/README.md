# GM5 Screen native iPad wrapper

An optional WKWebView shell for the GM5 web display. It hides the iPad status
bar and home indicator, keeps the screen awake, reconnects when the bridge is
unavailable, and opens the page in `?kiosk` mode.

**No prebuilt IPA is distributed.** Build it with your own Apple developer
signing. The browser version works without this wrapper.

## Requirements

- macOS with Xcode 27 or later (developed against Xcode 27 on macOS 27)
- [XcodeGen](https://github.com/yonaskolb/XcodeGen)
- An Apple developer team for signing. A free Personal Team works, but its
  builds expire after seven days
- An iPad on the same network as the bridge

## Build

```sh
cd ios/GM5Screen
xcodegen generate
open GM5Screen.xcodeproj
```

In the target's Signing & Capabilities tab:

1. Set **Team** to your team
2. Change the bundle identifier from `com.example.gm5screen` to one you control
3. Select your iPad and run

The deployment target is iOS 16.0. The target is iPad-only and portrait.

## First launch

The wrapper has no default bridge address. On first launch it asks for the
bridge URL shown on the PC, including `/?kiosk`. For example:

```text
http://192.168.1.50:8080/?kiosk
```

The address is saved in the app's UserDefaults. Long-press the display for
1.6 seconds to change it later.

## Files

- `project.yml` — XcodeGen project specification
- `Sources/AppDelegate.swift` — app lifecycle
- `Sources/SceneDelegate.swift` — window and root view controller
- `Sources/GM5ViewController.swift` — WKWebView, first-run setup, retry, and
  long-press address editing
- `Resources/Assets.xcassets` — app icon and launch background

`Info.plist` and `GM5Screen.xcodeproj` are generated files and are ignored by
Git. Change `project.yml` and regenerate them.
