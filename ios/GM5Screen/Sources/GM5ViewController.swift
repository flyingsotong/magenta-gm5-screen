// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Alan Soon

import UIKit
import WebKit

final class GM5ViewController: UIViewController, WKNavigationDelegate {
    private let defaultsKey = "bridgeURL"
    private var webView: WKWebView!
    private var retryTimer: Timer?
    private var hintLabel: UILabel!
    private var didOfferSetup = false

    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
    override var preferredStatusBarUpdateAnimation: UIStatusBarAnimation { .fade }
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge { .all }

    private var bridgeURL: URL? {
        guard let saved = UserDefaults.standard.string(forKey: defaultsKey),
              let url = URL(string: saved),
              let scheme = url.scheme?.lowercased(),
              scheme == "http" || scheme == "https",
              url.host != nil else {
            return nil
        }
        return url
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black

        let configuration = WKWebViewConfiguration()
        configuration.allowsInlineMediaPlayback = true
        configuration.mediaTypesRequiringUserActionForPlayback = []

        let webView = WKWebView(frame: .zero, configuration: configuration)
        webView.translatesAutoresizingMaskIntoConstraints = false
        webView.navigationDelegate = self
        webView.isOpaque = false
        webView.backgroundColor = .black
        webView.scrollView.backgroundColor = .black
        webView.scrollView.isScrollEnabled = false
        webView.scrollView.bounces = false
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.allowsBackForwardNavigationGestures = false
        webView.allowsLinkPreview = false
        view.addSubview(webView)
        NSLayoutConstraint.activate([
            webView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            webView.topAnchor.constraint(equalTo: view.topAnchor),
            webView.bottomAnchor.constraint(equalTo: view.bottomAnchor)
        ])
        self.webView = webView

        let label = UILabel()
        label.textColor = .white
        label.numberOfLines = 0
        label.textAlignment = .center
        label.font = .preferredFont(forTextStyle: .body)
        label.translatesAutoresizingMaskIntoConstraints = false
        label.isHidden = true
        view.addSubview(label)
        NSLayoutConstraint.activate([
            label.centerYAnchor.constraint(equalTo: view.centerYAnchor),
            label.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 32),
            label.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -32)
        ])
        hintLabel = label

        let longPress = UILongPressGestureRecognizer(target: self, action: #selector(handleLongPress(_:)))
        longPress.minimumPressDuration = 1.6
        longPress.cancelsTouchesInView = true
        webView.addGestureRecognizer(longPress)

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(willEnterForeground),
            name: UIApplication.willEnterForegroundNotification,
            object: nil
        )

        if bridgeURL == nil {
            showHint("Long-press anywhere to enter the GM5 bridge address.")
        }
        loadBridge()
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        UIApplication.shared.isIdleTimerDisabled = true
        if bridgeURL == nil && !didOfferSetup {
            didOfferSetup = true
            presentBridgeSettings()
        }
    }

    @objc private func willEnterForeground() {
        UIApplication.shared.isIdleTimerDisabled = true
        if webView.url == nil {
            loadBridge()
        }
    }

    private func loadBridge() {
        retryTimer?.invalidate()
        retryTimer = nil
        guard let url = bridgeURL else {
            showHint("Long-press anywhere to enter the GM5 bridge address.")
            return
        }
        hintLabel.isHidden = true
        webView.load(URLRequest(
            url: url,
            cachePolicy: .reloadIgnoringLocalCacheData,
            timeoutInterval: 10
        ))
    }

    private func showHint(_ text: String) {
        hintLabel.text = text
        hintLabel.isHidden = false
    }

    private func scheduleRetry() {
        guard bridgeURL != nil else {
            showHint("Long-press anywhere to enter the GM5 bridge address.")
            return
        }
        guard retryTimer == nil else { return }
        retryTimer = Timer.scheduledTimer(withTimeInterval: 2.5, repeats: false) { [weak self] _ in
            self?.retryTimer = nil
            self?.loadBridge()
        }
    }

    private func isCancelled(_ error: Error) -> Bool {
        (error as NSError).code == NSURLErrorCancelled
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        retryTimer?.invalidate()
        retryTimer = nil
        hintLabel.isHidden = true
    }

    func webView(
        _ webView: WKWebView,
        didFail navigation: WKNavigation!,
        withError error: Error
    ) {
        if !isCancelled(error) {
            showHint("Can't reach the GM5 bridge. Retrying...\nLong-press to change the address.")
            scheduleRetry()
        }
    }

    func webView(
        _ webView: WKWebView,
        didFailProvisionalNavigation navigation: WKNavigation!,
        withError error: Error
    ) {
        if !isCancelled(error) {
            showHint("Can't reach the GM5 bridge. Retrying...\nLong-press to change the address.")
            scheduleRetry()
        }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        loadBridge()
    }

    @objc private func handleLongPress(_ recognizer: UILongPressGestureRecognizer) {
        guard recognizer.state == .began else { return }
        presentBridgeSettings()
    }

    private func presentBridgeSettings() {
        let alert = UIAlertController(
            title: "GM5 Bridge",
            message: "Enter the bridge address shown on the PC, including /?kiosk. Example: http://192.168.1.50:8080/?kiosk",
            preferredStyle: .alert
        )
        alert.addTextField { field in
            field.placeholder = "http://<PC address>:8080/?kiosk"
            field.text = self.bridgeURL?.absoluteString ?? ""
            field.keyboardType = .URL
            field.autocapitalizationType = .none
            field.autocorrectionType = .no
            field.clearButtonMode = .whileEditing
        }
        alert.addAction(UIAlertAction(title: "Cancel", style: .cancel))
        alert.addAction(UIAlertAction(title: "Load", style: .default) { [weak self, weak alert] _ in
            guard let self,
                  let raw = alert?.textFields?.first?.text?
                    .trimmingCharacters(in: .whitespacesAndNewlines),
                  let url = URL(string: raw),
                  let scheme = url.scheme?.lowercased(),
                  scheme == "http" || scheme == "https",
                  url.host != nil else {
                DispatchQueue.main.async {
                    self?.presentInvalidURLError()
                }
                return
            }
            UserDefaults.standard.set(url.absoluteString, forKey: self.defaultsKey)
            self.didOfferSetup = true
            self.loadBridge()
        })
        present(alert, animated: true)
    }

    private func presentInvalidURLError() {
        let alert = UIAlertController(
            title: "Invalid bridge address",
            message: "Enter a full URL that starts with http:// or https://.",
            preferredStyle: .alert
        )
        alert.addAction(UIAlertAction(title: "OK", style: .default) { [weak self] _ in
            DispatchQueue.main.async {
                self?.presentBridgeSettings()
            }
        })
        present(alert, animated: true)
    }
}
