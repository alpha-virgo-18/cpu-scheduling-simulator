# Setting up “Continue with Google”

The simulator signs users in with Google using **OAuth 2.0 for installed (desktop) apps**:
it opens your normal web browser at Google's sign-in page, Google sends the result back to
a temporary address on your own computer (`http://127.0.0.1:<random port>`), and the app
verifies Google's signed ID token. Your Google password is never seen by the app.

Google only allows this for apps registered in a **Google Cloud project**. You create the
registration once with your own Google account (free, no billing needed) and save one file
in the project folder. Until then the Google button stays disabled and everything else
(local accounts, guest mode) works normally.

Time needed: about 10 minutes.

---

## 1. Create a Google Cloud project
1. Open <https://console.cloud.google.com/> and sign in with your Google account.
2. Accept the terms of service if asked.
3. Click the **project picker** at the top of the page → **New Project**.
4. Project name: `CPU Scheduling Simulator` (any name works). Organisation: *No organisation*.
5. Click **Create** and make sure the new project is selected in the project picker.

## 2. Configure the OAuth consent screen
Google renamed this page: the consent screen now lives in **Google Auth Platform**, whose left
menu has **Overview, Branding, Audience, Clients, Data access**. To get there, either:
- open <https://console.cloud.google.com/auth/overview> directly, or
- type **Google Auth Platform** in the search bar at the top of the console, or
- open **☰ → APIs & Services → OAuth consent screen** (it redirects to Google Auth Platform).

Check that your new project is selected in the project picker at the top.

1. On the **Overview** page click **Get started** (older consoles: **Configure consent screen**).
2. **App information**
   - App name: `CPU Scheduling Simulator`
   - User support email: your e-mail address
3. **Audience**: choose **External**. (*Internal* is only available to Google Workspace
   organisations.)
4. **Contact information**: your e-mail address.
5. Agree to the user data policy and click **Create**.
6. **Data access / Scopes** (optional): the app asks only for `openid`, `email` and `profile`,
   which are basic scopes that need no Google review. You may add them under **Data access →
   Add or remove scopes**, but sign-in works without this step.
7. **Audience → Test users**: click **Add users** and enter the Google addresses that may sign
   in (yours, your project partner's, your instructor's). Up to 100 test users are allowed.
8. Leave the **Publishing status** (on the **Audience** page) as **Testing**.

> While the app is in *Testing*, only the test users from step 7 can sign in, and Google
> shows a “Google hasn't verified this app” notice. That is expected for a student project:
> click **Continue**. Publishing (verification) is not needed.

## 3. Create the Desktop OAuth client
1. Open **Google Auth Platform → Clients** (<https://console.cloud.google.com/auth/clients>;
   older consoles: **APIs & Services → Credentials**).
2. Click **Create client** (older consoles: **Create credentials → OAuth client ID**).
3. Application type: **Desktop app**. Name: `CPU Scheduling Simulator (desktop)`.
4. Click **Create**, then **Download JSON** in the dialog that appears.
   **Download it right away:** Google may not let you view or download the client secret again
   later. If you missed it, open the client, click **Add secret** and download the JSON again,
   or simply create a new Desktop client.

## 4. Put the file in the project
1. Create a folder named `config` inside the project folder (next to `main.py`).
2. Move the downloaded file there and rename it to **`google_oauth_client.json`**:

   ```
   CPU_Scheduling_Simulator\
   ├── main.py
   └── config\
       └── google_oauth_client.json
   ```
3. Restart the simulator. The **Continue with Google** button is now enabled.

The file contains a *client ID* and a *client secret*. For desktop apps Google treats the
secret as non-confidential, but it still identifies **your** project, so the file is listed
in `.gitignore` and must not be committed, shared or uploaded.

## 5. Try it
1. Start the app → **Continue with Google**.
2. Your browser opens Google's sign-in page. Choose a **test user** account.
3. Approve the request (name, e-mail address and profile picture).
4. The browser shows “Signed in — you can close this tab”. Return to the simulator.

What happens next:
- **New Google user** → a local account is created from your Google name and e-mail.
- **E-mail already used by a local account** → the app asks for that account's password once
  to link Google to it (accounts are never merged silently).
- **Returning user** → you are signed straight in.

## Troubleshooting
| Message | Cause and fix |
|---|---|
| *Google sign-in is not set up on this computer* | `config\google_oauth_client.json` is missing or misnamed (step 4). |
| *The Google client file is for a “Web application”* | Create a **Desktop app** client instead (step 3). |
| Browser shows **Error 403: access_denied** | The account is not a test user — add it in step 2.7. |
| Browser shows **Error 400: redirect_uri_mismatch** | The client is not of type *Desktop app* (step 3). |
| *You cancelled the Google sign-in* | You closed or declined the consent page; try again. |
| *Google sign-in timed out* | Finish signing in within 3 minutes of pressing the button. |
| *Could not reach Google* | Check the internet connection (local accounts work offline). |

## What the app stores
Only your Google account ID, e-mail address, name and profile-picture URL, in
`cpu_scheduler.db` on this computer. Google access tokens are discarded immediately after
the ID token is verified; nothing is sent anywhere else.
