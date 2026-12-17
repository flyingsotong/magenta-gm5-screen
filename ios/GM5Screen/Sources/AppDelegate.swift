// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Alan Soon

import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        UIApplication.shared.isIdleTimerDisabled = true
        return true
    }
}
