# Opengram for iOS

Source patch for [Telegram-iOS 13.5](https://github.com/TelegramMessenger/Telegram-iOS/tree/4334a025cfdfcbf10ed5d98d5f07914797e7c19f). GPL-2.0-or-later. Independent project for local testing. Review the [Telegram API terms](https://core.telegram.org/api/terms) before use. Some experimental features conflict with the terms. Do not distribute test binaries.

Apply Opengram.patch with git apply --index against the pinned checkout. See OPENGRAM.ru.md in the patched tree for local build instructions and limitations. The language switch is under Settings → Privacy and Security → Opengram. The default is English. Local Premium changes appearance only. Telegram account permissions remain unchanged.

## Test build

The manual workflow uses the upstream test configuration and no personal signing credentials. In your own public repository, set the Actions variable RECIPIENT_PEM to your public X.509 encryption certificate in PEM format. Keep the corresponding private key offline. Run the workflow as the owner from main. The artifact contains only an encrypted archive, retained for one day.

    openssl smime -decrypt -binary -inform DER -in Opengram.ipa.enc -inkey recipient.key -recip recipient.pem -out Opengram.ipa

Check the SHA-256 printed by the packaging step before signing locally. No push extensions are included. A successful build does not verify behavior on an iPhone.
