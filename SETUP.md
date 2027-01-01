# Setup (ek baar, ~30-40 minute)

Tokens aur passwords sirf aap daaloge. Claude kabhi token nahi dekhta ya daalta.

## 1. GitHub repo banao

1. github.com pe naya repo: naam `creditkahisaab-studio`, **Public**.
   Public isliye ki Instagram ko slides ek public link se uthani hoti hain. Repo mein sirf posts, captions aur code rahega, koi password ya token nahi. (Drafts bhi public dikhenge; jo cheez abhi bahar nahi aani chahiye, wo yahan mat daalo.)
2. Is zip ki saari files repo mein push karo:
   ```bash
   unzip creditkahisaab-studio.zip && cd creditkahisaab-studio
   git init && git add . && git commit -m "Hisaab Studio"
   git branch -M main
   git remote add origin https://github.com/<aapka-username>/creditkahisaab-studio.git
   git push -u origin main
   ```

## 2. Panel chalu karo (GitHub Pages)

1. Repo → **Settings → Pages** → Source: "Deploy from a branch" → Branch `main`, folder `/docs` → Save.
2. 1-2 minute baad panel yahan khulega: `https://<aapka-username>.github.io/creditkahisaab-studio/`
3. Panel ke liye token: GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate:
   - Repository access: *Only select repositories* → `creditkahisaab-studio`
   - Permissions → Repository → **Contents: Read and write** (bas itna)
4. Panel kholo → **Settings** → repo `<username>/creditkahisaab-studio`, token paste → Save.
   Token sirf aapke browser mein save hota hai. Phone pe bhi panel use karna hai toh wahan bhi ek baar daalo.

## 3. Instagram API (Meta)

1. Instagram account **Professional** (Creator ya Business) hona chahiye. App → Settings → Account type.
2. https://developers.facebook.com → **My Apps → Create app**
   - Use case: **"Manage messaging & content on Instagram"** (Instagram API with Instagram login)
   - App type puche toh **Business**.
3. App dashboard → Instagram → **API setup with Instagram login**
   - "Generate access tokens" → **Add account** → @everysavingcounts se login → permissions allow karo
     (`instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_insights`; teesra wala "Kya chal raha hai" dashboard ke views/comments ke liye zaroori hai).
   - Jo token dikhe use copy karo (60 din chalta hai; monthly refresh neeche).
4. Apna Instagram user ID nikalo. Browser mein kholo (token apna daalo):
   `https://graph.instagram.com/v27.0/me?fields=user_id,username&access_token=TOKEN`
   Jawab mein `user_id` wala number copy karo.
5. App ko "Live" karne ki zarurat nahi. App aapka hai aur account bhi aapka, toh development mode mein bhi apne account pe post ho jaata hai. Meta mana kare toh App roles → Roles mein apna account tester/admin add karo.

## 4. Secrets daalo

Repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Naam | Value |
|---|---|
| `IG_USER_ID` | step 3.4 ka `user_id` |
| `IG_ACCESS_TOKEN` | step 3.3 ka token |
| `GH_ADMIN_TOKEN` *(optional, monthly auto-refresh ke liye)* | naya fine-grained token, sirf is repo, permission **Secrets: Read and write** |

Facebook Login wala token use kar rahe ho (Instagram Login nahi)? Tab **Variables** tab mein `IG_API_HOST` = `graph.facebook.com` daalo.

## 5. Test

1. Repo → **Actions** → "Publish approved posts" → **Run workflow** → "Dry run" ON → Run. Hara (green) aana chahiye.
2. Panel → "Approve karna hai" → ek post kholo → **Abhi post karo**. 15-20 minute mein Instagram pe live; panel ke "Post ho gaye" tab mein link aa jayega.
3. Actions → "Update post stats" → Run workflow. Panel ke "Kya chal raha hai" tab mein aapke posts (app se khud daale hue bhi) category ke hisaab se dikhenge.
4. Laal (red) hua toh panel ke "Dikkat" tab mein reason dikhega. Wahi Claude ko bhej do.

## 6. YouTube ke numbers (free, 5 minute)

1. https://console.cloud.google.com → naya project → **APIs & Services → Library** → "YouTube Data API v3" → **Enable**.
2. **Credentials → Create credentials → API key**. Key ko **Restrict key → YouTube Data API v3** karo.
3. Repo → Settings → Secrets and variables → Actions → **New repository secret**: `YT_API_KEY` = wo key.
4. Channel ka handle alag ho toh **Variables** tab mein `YT_HANDLE` daalo (default: `everysavingcounts`).
5. Actions → "Update post stats" → **Run workflow**.

API key se views, likes, comments aur subscribers milte hain. Watch time aur retention private hote hain: YouTube Studio mein dekho.
Dhyan rahe: repo public hai, toh `stats/` ke numbers bhi public hain.

## Roz ka kaam (2 minute)

Panel kholo → "Approve karna hai" → post kholo, "Kyun banaya", "Kyun chal sakta hai" aur Sources padho, caption theek karo, din/time chuno → **Haan**. Bas.
"Is hafte ka plan" mein dotted wale sirf suggestion hain; un par "haan" nahi kiya toh wo post nahi honge.

## Limits

- Instagram API: 24 ghante mein 100 API posts tak (humein 1-2 chahiye).
- GitHub ka 15-minute schedule kabhi kabhi 5-20 minute late chalta hai. 7:30 ka post 7:30-7:50 ke beech jayega.
- API se sirf feed posts/carousels jaate hain. Story, music, collab aur product tags app se khud karne honge.
- Reels bhi API se ja sakti hain, par abhi publisher sirf photo/carousel karta hai. Reel recording aane lage toh jod denge.

## Stats

- "Update post stats" Action din mein 2 baar (8:47 aur 20:47 IST) last 50 posts ke views, reach, likes, comments, saves, shares laata hai.
- Studio se gaye posts ki category post.json se aati hai; app se khud daale posts ki category caption padh ke andaaza lagaya jaata hai (panel mein * ke saath).
- Meta ke numbers 48 ghante tak late ho sakte hain. Carousel ki alag-alag slides ke numbers Meta nahi deta.
