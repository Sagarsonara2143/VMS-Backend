# VMS email delivery

Registration, recovery and invitations share Django's mail settings. Choose one mode. Local mode is the default and uses a development catcher. Gmail mode sends real email to the recipient entered in each workflow. Use only authorized test recipients. Test settings use Django's in-memory backend.

## Transactional messages

Django renders `templates/email/notification.html` and `notification.txt` via `common/mail.py`. Each message has one recipient and both MIME alternatives. Keep codes and token links out of subjects and preview headings. HTML uses inline styles and no remote tracking assets. Include the templates directory in deployment artifacts.

| Message | When it is sent | Next step |
|---|---|---|
| Verification | Registration or resend with an available company code | Enter the code within 10 minutes. |
| Receipt | After verified public submission commits or a matching pending payment recovery request | Save the company code and private seven-day payment link. |
| Invitation | New administrator after activation or eligible resend | Choose a password within 30 minutes. |
| Password reset | Eligible account requests recovery | Reset within 30 minutes. |

Console shows MIME source. Use a private catcher for visual inspection of both alternatives. Verify narrow screens, fallback links and email client rendering before rollout. Delivery is synchronous. A failed verification send returns 503. A failed receipt logs a sanitized warning and leaves the committed registration intact. There is no automatic retry or historical receipt distribution.

## Console preview

For a one-run preview, stop the local Django server and start it in a private interactive terminal with this command.

```bash
VMS_EMAIL_MODE=console python manage.py runserver
```

Trigger registration with synthetic details. Django displays the email headers and body in that terminal without connecting to SMTP. No password or catcher is needed. Use only test accounts. Messages may contain usable codes and private links. Avoid shared terminals, recordings, screenshots and log capture. Production and redirected stdout reject console mode.

To keep preview mode across restarts, set `VMS_EMAIL_MODE=console` in the private backend environment. Run `python manage.py check_local_mail` in the same environment to confirm the mode. Restart Django with `VMS_EMAIL_MODE=smtp` to resume real delivery. A preview does not verify delivery.

## Gmail SMTP

Both `smtp` and the existing `gmail` mode select Gmail. SMTP failures never switch to console.

1. Sign in to the VMS support Google account and enable 2-Step Verification. Follow [Google’s App Password instructions](https://support.google.com/accounts/answer/185833?hl=en) to create a dedicated VMS credential at [App Passwords](https://myaccount.google.com/apppasswords). Some account policies disable this feature. If unavailable, keep local mode until a supported authorization method is configured.
2. Add the following to the backend's private local environment. Fill the last value privately with the 16-character App Password. Never enter the main account password, share the credential in chat, or put it in Vite configuration. Shell settings take precedence over local file values.

```dotenv
VMS_EMAIL_MODE=smtp
EMAIL_HOST_USER=vms9support@gmail.com
EMAIL_HOST_PASSWORD=
```

3. Restart Django. The configured sender is VMS Support using the same mailbox as the login. Django uses [Google's SMTP server](https://support.google.com/mail/answer/7104828?hl=en) at `smtp.gmail.com` on port 587 with STARTTLS. Invalid credentials never trigger a fallback to unencrypted delivery.
4. Run the following from the backend virtual environment to authenticate and issue NOOP without sending mail or reading the inbox.

```bash
python manage.py check_local_mail --gmail
```

A successful login confirms SMTP access only. Test delivery with a mailbox you control. Password reset and invitation links use VMS_FRONTEND_ORIGIN, so localhost links work on the development machine only. Mailpit is optional in this mode. Switch back with VMS_EMAIL_MODE=local and restart Django.

## Local catcher

Use synthetic addresses and a private development computer. Local mode connects to 127.0.0.1 port 1025. The following steps assume Django runs on the host or in WSL.

## Check the existing listener

Run in the activated backend environment.

```bash
python manage.py check_local_mail
```

The command checks for an SMTP response to NOOP on the configured loopback listener. It sends no message and reads no inbox. A successful probe confirms connectivity only.

## Optional local inbox

Skip this section if a suitable catcher already listens on port 1025. If you approve downloading a development image, use the [Mailpit Docker instructions](https://mailpit.axllent.org/docs/install/docker/) with both ports limited to loopback. The following command creates a local temporary container. Docker may download the image. For a shared development standard, pin a reviewed image digest.

```bash
docker run --detach --rm --name vms-mailpit \
  --publish 127.0.0.1:1025:1025 \
  --publish 127.0.0.1:8025:8025 \
  axllent/mailpit
```

Repeat the check. Open [the local inbox](http://127.0.0.1:8025/) on the same computer. Do not forward mail or expose the inbox over the network. Keep verification codes and reset links out of logs, screenshots and chat. When finished, `docker stop vms-mailpit` removes this temporary container and its captured messages. Repeat the run command for another session.

## Registration acceptance check

1. Start Django with one development process and the React frontend. Open [Register your company](http://localhost:5173/#register). Complete Company, Location and Contact with synthetic data.
2. Check for one message in the selected inbox or preview terminal. Verify shows the remaining validity and the wait before another send. Avoid reloading because the form is kept in memory.
3. After the 60-second cooldown, choose **Resend code**. Check that the timer restarts, the previous entry clears and the previous code fails for unchanged details. A failed delivery leaves an earlier unexpired code valid. If rate limited, wait for the displayed delay.
4. With an approved isolated test database, submit the latest code once. Verify a pending application and no active membership. Confirmed subscription payment triggers activation and a separate password setup email.
5. Check expiration after ten minutes. A Django restart clears local proof state. A browser timer is informational and Django validates every submission.

See the [onboarding API](contracts/onboarding.md) and [recovery contract](contracts/recovery.md) for details.

## Registration and provider invitations

A provider invitation points to public registration. A separate six-digit code confirms the administrator address. After payment, a separate account setup link establishes the password. Keep all three messages private. See the [invitation limits and verification flow](contracts/onboarding.md#provider-invitation).
