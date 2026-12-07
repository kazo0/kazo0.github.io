---
title: "One Day at a Time - Rebuilding Daily Reflection"
category: uno-general
header:
  teaser: /assets/images/daily-reflection/hero.png
  og_image: /assets/images/daily-reflection/hero.png
tags: [personal, recovery, sobriety, daily-reflection, xamarin, maui, uno-platform, uno, mvux, agents, migration]
---

This one is going to be a little different.

A little tidbit about myself: I am an alcoholic and addict! Thankfully, I have been clean and sober for several years now, and recovery has become a central part of my life.

Most of my 20's were spent in a very dark and chaotic place, filled with turmoil and self-destruction. I struggled with addiction, depression, and anxiety, with no plans of seeing my 30's. I sit here now, 37 years old, arthritis in both my hands and knees, a full head of baldness, and declining eyesight. And I wouldn't trade it for the world. Getting old sure as hell beats being dead.

Throughout my early recovery, I found that small daily rituals helped me stay grounded and focused on my sobriety. One of those rituals was reading a daily reflection and keeping track of my sober time. Being the nerd that I am, I naturally built a little app to help me with it.

It's called [Daily Reflection][daily-reflection] and I've spent the better part of a year rebuilding it. I'm happy to announce that v4 is now live on both the [App Store][app-store] and [Google Play][google-play]. So let's talk about the app, how I built it the first time, and how it got rebuilt on Uno Platform with a lot of help from Claude.

## The OG App

Daily Reflection is a small, quiet app that does three things.

It shows you a daily reading. The content comes from the book Daily Reflections, a collection of daily meditations written by A.A. members for A.A. members. Each day has a title, a quote from A.A. literature, and a short first-person reflection. There are 366 of them.

It counts your sobriety time. You set the date you got sober and the app tells you how long it's been, either in years, months, and days, or just in days if that's how you like to count it. At the bottom of that sobriety time is a single line:

> One day at a time.

And it reminds you, with an optional daily notification so the reading shows up at a time that works for you.

<figure>
    <a href="/assets/images/daily-reflection/original-screens.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/original-screens.png" alt="The original 2020 Daily Reflection app showing the reading screen and the sober-time screen on iOS"/></a>
    <figcaption><em>The original 2020 Daily Reflection app showing the reading screen and the sober-time screen on iOS</em></figcaption>
</figure>

That's the 2020 version above, and it's the whole app. No accounts, no backend, no analytics, no tracking. The tagline on the store graphic is "Recovery, Unity, Service." It's the least commercial thing I've ever shipped and the one I'm most attached to. I figured if it helped me then it might help someone else in the rooms too.

## How I Built It Back in 2020

I first built Daily Reflection in the fall of 2020, and I built it the way I built everything back then: Xamarin.Forms. Specifically Xamarin.Forms 4.8, with the Material visual applied across the app and Shell handling the three-tab navigation.

Even though it's tiny, I gave it a real layered architecture, because I wanted it testable and I wanted to enjoy working on it. There were four shared `netstandard2.0` libraries:

| Layer | What lives there |
| --- | --- |
| **Core** | Constants and small helpers, like the `StripHtml` extension that cleans up the reading text. |
| **Data** | The reflection model and database access. |
| **Services** | The business layer, wrapping data and platform features behind interfaces. |
| **Presentation** | The view models, messages, and everything the UI binds to. |

A couple of decisions from back then that I'm still happy with. The content ships as an embedded, read-only SQLite database: all 366 reflections baked into the app as a resource, copied out on first launch and queried by month and day. No network, ever. The app works on a plane or in a basement meeting.

The fun[^fun] part was the dependency injection. I ran the full .NET Generic Host inside a Xamarin app, wiring it up in `Startup.cs` roughly like this:

```csharp
Host.CreateDefaultBuilder()
    .ConfigureServices(services => services
        .AddCoreServices()
        .AddDataServices()
        .AddAppServices()
        .AddPresentation()
        .AddPages())
    .Build();
```

To keep the view models testable I wrapped the platform bits behind interfaces with [Xamarin.Essentials.Interfaces][xamarin-essentials-interfaces], and there were NUnit and Moq unit tests plus Xamarin.UITest[^uitest] UI tests. Notifications were the one genuinely platform-specific piece, hidden behind an `INotificationService`. The whole thing built and signed itself through Azure Pipelines.

It got a few small fixes over the next couple of years, and then, honestly, it mostly sat there. It worked, so I stopped touching it.

## Xamarin Died, Along With A Piece Of My Heart

Xamarin is end of life. The tooling moved on, and a codebase pinned to Xamarin.Forms 4.8 is a codebase on borrowed time. My little recovery app was creeping closer and closer to the app store deadlines to bump to a newer minimum target SDK version. So about a year ago I decided to give it a proper modern foundation, and to do it in a way that would teach me something.

## The Pilot

I didn't touch the original repo at first. Instead I set up a [second repository][gh-daily-reflection-ports] as a multi-head monorepo. The four shared libraries moved up to `net10.0` almost unchanged, and on top of them I added a .NET MAUI head, an Uno Platform head, and an Avalonia head that I spun up mostly out of curiosity. The Xamarin app stayed in as a git submodule for reference, and each head got its own bundle ID so I could install them right next to the original on the same phone.

<figure>
    <a href="/assets/images/daily-reflection/pilot-architecture.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/pilot-architecture.png" alt="Diagram of the pilot monorepo: .NET MAUI, Uno Platform, and Avalonia heads on top of one stack of shared libraries (Presentation, Services, Data, Core), with the original Xamarin.Forms app off to the side as a git submodule"/></a>
</figure>

That repo was never meant to be the product. It was a pilot. Because the same view models drove both the MAUI and Uno heads, it turned into a really honest comparison, and the differences all lived in a thin layer:

- **Navigation.** MAUI leans on Shell. Uno doesn't have it, so the Uno head used Uno.Extensions navigation regions together with the Toolkit `TabBar`.
- **Rendering the readings.** The reading text has a little HTML in it, italics and line breaks. MAUI renders that natively with `Label TextType="Html"`. Uno's `TextBlock` doesn't do HTML, so the Uno head parses the markup into `Run` and `LineBreak` inlines.

What stayed exactly the same is the part I find most encouraging. The business logic didn't care which UI framework sat on top of it. That's the payoff for having drawn those layers cleanly back in 2020.

<figure>
    <a href="/assets/images/daily-reflection/before-after.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/before-after.png" alt="The October 22 reading, True Tolerance, in the 2020 Xamarin app on iOS on the left and in the shipped Uno app on Android on the right"/></a>
    <figcaption>The same reading, then and now: the 2020 Xamarin app on iOS, and the shipped Uno app on Android.</figcaption>
</figure>

## Letting the Agents Do the Migration

I had done a first pass at migrating the app from XF to MAUI myself, but it was more of a mechanical translation than a thoughtful port. After this initial migration, I had a baseline MAUI app that would be a perfect starting point as something to drive the Uno migration from.

This became one of my first real experiments with AI-driven migration. I set it up deliberately so I could watch how well that works on a real, if small, production codebase.

The migration brief lives in the repo as [`prompt.md`][gh-prompt]. It's strict on purpose. The main rule I cared about most:

> Always query Uno Platform Docs MCP before replacing any MAUI API/control/navigation/binding. Include the citation of the doc answer in your explanation for each change.

Don't guess, look it up, and don't break the thing that already works. Remember, this was well before we had any sort of [Agent Skills]({% post_url 2026-02-23-agent-skills-intro %}) for Uno Platform or MAUI. We were still deep in the ancient era of prompt engineering.

I ran the first pass, the mechanical MAUI to Uno migration, with GitHub Copilot driving and the Uno Docs MCP as its source of truth. The full transcript is committed as a [`genlog.md`][gh-genlog], and it's a fascinating read. That got me a compiling Uno app. But compiling is not the same as correct.

So for the second pass I brought in Claude Code and gave it a different job: be adversarial. It read all three implementations and wrote a [gap analysis][gh-gap-analysis]. Version tracking that hadn't carried over. HTML emphasis in the readings getting flattened. A share action with a race condition. The unglamorous drift a mechanical port always leaves behind.


<details class="transcript" markdown="1">
<summary>A preview of the gap analysis for just one of the pages</summary>

This section is a focused, file‑level diff between the **original Xamarin.Forms app** (`heads/DailyReflection.Xamarin/…`) and the **Uno port** (`heads/DailyReflection.Uno/…`). It supersedes the higher‑level §5/§8 by going through every page, service, manifest, and lifecycle hook concretely. Items are grouped by severity:

* 🔴 **Functional gap** — a feature, behaviour or guarantee from the Xamarin app is missing or broken on the Uno port.
* 🟠 **Behavioural drift** — the feature still works but behaves differently (different data, identifiers, wording, persistence, etc.).
* 🟡 **Quality / parity issue** — code‑style, testability, or porting cleanliness gaps that don't break the user experience but should be closed.

### 10.1 Daily Reflection page

Reference files:
* Xamarin: `Views/DailyReflectionView.xaml(.cs)`
* Uno: `Views/DailyReflectionPage.xaml(.cs)`

| # | Severity | Gap | Detail |
|---|---|---|---|
| 10.1.1 | 🔴 | **HTML inline emphasis is lost.** | The DB stores the *Reading* with `<i>…</i>` tags and the copyright string as `From the book <i>Daily Reflections</i><br>…`. Xamarin renders these via `Label TextType="Html"`. The Uno port pipes everything through `HtmlToTextConverter` (`StringExtensions.StripHtml`) and applies a single `FontStyle="Italic"` at the `TextBlock` level. So the *Title* and *Thought* fields lose any inline italics they may carry, the `<br>` in the copyright line collapses, and any future markup added to the DB will silently disappear. Closing the gap requires either a `RichTextBlock` with an inline parser or pre‑processing the DB strings into `Run`s. |
| 10.1.2 | 🔴 | **Loading & empty/error logic is not equivalent.** | Xamarin combines `HasError` and `GetReflectionCommand.IsRunning` via `AllFalseMultiConverter` so that the content stack hides while the spinner shows. Uno's `ShowContent(bool, bool)` helper returns `Visible` only when both are false — fine — but the `ProgressRing` is layered *under* the StackPanel inside the same `Grid`, while in Xamarin the `ActivityIndicator` is the last child of the `Grid` (so it z‑orders on top). Net effect: on Uno the `ProgressRing` is partially hidden behind whatever content was previously rendered; on Xamarin it sits centred above. |
| 10.1.3 | 🟠 | **The "first label" iOS workaround is gone.** | Xamarin places an empty `Label TextType="Html"` with `HeightRequest=0` as the first child on iOS only (commented "first element with TextType='Html' doesn't get rendered on first load for some reason"). Because Uno strips HTML entirely, the workaround is moot — but worth flagging in case a future Uno port re‑adds HTML rendering, the same iOS first‑load bug may resurface. |
| 10.1.4 | 🟠 | **Initial load semantics differ.** | Xamarin: `OnAppearing` calls `vm.Init()` via `MainThread.BeginInvokeOnMainThread`, and `Init` guards via `_initialized` so the call is once‑per‑VM. Uno: `Loaded` fires `GetDailyReflectionCommand.ExecuteAsync(null)` directly with no idempotency guard — every time the page is materialised the command re‑runs. Combined with 10.1.5, this means navigating away and back re‑hits the database. `vm.Init()` is never called on the Uno port at all. |
| 10.1.5 | 🟠 | **Page lifetime differs.** | Xamarin's Shell holds one `DailyReflectionView`; `OnAppearing` fires per visit. Uno registers `DailyReflectionPage` as `Transient` (App.xaml.cs line 56) and uses `Region.Navigator="Visibility"` — depending on how the region navigator caches, the page may be either kept hidden (singleton‑ish) or recreated. Either way, `Loaded` is *not* the same event boundary as `OnAppearing`. |
| 10.1.6 | 🟠 | **Toolbar / title placement.** | Xamarin sets `Title="{Binding Date, StringFormat='{0:MMMM d}'}"` on the page so Shell renders it as the navigation‑bar title. Uno injects the formatted date into `CommandBar.Content` instead — visually the title sits inside the toolbar rather than as a navigation title. |
| 10.1.7 | 🟠 | **`EventToCommand` replaced with code‑behind.** | The `DateChangedEventArgsConverter` in `/Converters` is unused; Uno's `DatePickerFlyout_DatePicked` mutates the VM directly. Functionally equivalent, but moves logic out of XAML. |
| 10.1.8 | 🟡 | **Automation IDs are not applied.** | `DailyReflectionView.xaml` decorates every label and toolbar item with `AutomationId="{x:Static constants:AutomationConstants.DR_*}"`. The shared `DailyReflection.Core/Constants/AutomationConstants.cs` still ships those constants, but **no Uno page references them**. UI tests written against `DR_Reflection_Title`, `DR_Share_Reflection`, `DR_Change_Date`, etc. will not work against the Uno build. The WinUI equivalent is `AutomationProperties.AutomationId="..."`. |
| 10.1.9 | 🟡 | **Custom date picker is gone.** | Xamarin uses a `<controls:CustomDatePicker IsVisible="False">` driven by `EventToCommandBehavior` so the *Title‑bar* date format and behaviour stay consistent across Android/iOS via `CustomDatePickerRenderer`. Uno replaces this with `DatePickerFlyout` (modal). Visually different (a popup dialog vs. a focused inline picker) and not customised per‑platform. |
| 10.1.10 | 🟡 | **Page `Resources` dictionary contains a stale entry.** | `DailyReflectionPage.xaml` declares `<converters:PluralityConverter x:Key="YearsPluralityConverter">` even though it is never bound on this page; that resource only made sense on `SobrietyTimePage`. Likely a copy‑paste leftover. |

</details>

In late July the Uno head moved into the original repo, and that was the real turning point. One pull request, 273 files, and the Xamarin heads were gone. It kept the original bundle ID, so the stores see the new app as an update to the old one instead of a brand new listing.

I did have to write a rule for the agents along the way. The repo's `AGENTS.md` now opens with a hard rule: never bypass branch protection with admin rights. Branch, pull request, green checks, and I do the merging. I wrote it after I pushed a workflow fix straight to `master` myself, because my account is allowed to. If I can trip over that loophole, an agent certainly can.

## What Actually Shipped

The final app is one multi-targeted Uno project. It builds for Android, iOS, desktop, and WebAssembly, all rendered with Skia. The shared libraries still don't have a single platform `#if` in them, because everything platform-specific lives in the head.

A few things changed along the way that I'm quite happy with.

**MVUX replaced the MVVM Toolkit.** The old view models are now `partial record` models exposing feeds and states. The Sober Time tab derives its years, months, and days from a single sober date feed, and NodaTime is still doing the date math underneath. Some things you just don't rewrite.

**The color palette comes from a single seed.** There's no hand-written Light and Dark color file in this app. Uno Material generates the whole palette from the blue the Xamarin app used:

```xml
<MaterialToolkitTheme xmlns="using:Uno.Toolkit.UI.Material"
                      xmlns:ut="using:Uno.Themes">
    <MaterialToolkitTheme.Colors>
        <ut:ThemeColors PrimarySeed="#1976D2" />
    </MaterialToolkitTheme.Colors>
</MaterialToolkitTheme>
```

That's the [seed color feature][seed-colors-docs] in Uno.Themes doing exactly what it promises. The generated roles sit at Material 3 tone levels, so the primary isn't literally `#1976D2` anymore. If you need an exact value, you override that role.

<figure>
    <a href="/assets/images/daily-reflection/theme-light-dark.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/theme-light-dark.png" alt="The same reading in the Light and Dark themes side by side, with every color coming from the one seed"/></a>
</figure>

**The shell is responsive.** The Xamarin app was phone-only, so desktop never needed an answer before. On narrow windows you get the bottom `TabBar`. From 700px up, you get a vertical rail on the left. Both bars live in the visual tree at the same time and the Toolkit's `Responsive` markup extension flips their visibility:

```xml
<utu:ResponsiveLayout x:Key="ShellResponsiveLayout"
                      Narrow="0"
                      Normal="700" />

<utu:TabBar x:Name="SideTabs"
            Style="{StaticResource VerticalTabBarStyle}"
            Visibility="{utu:Responsive Layout={StaticResource ShellResponsiveLayout},
                                        Narrow=Collapsed,
                                        Normal=Visible}">
    ...
</utu:TabBar>
```

I tried `NavigationView` first, since it's the obvious choice, and it fought the Material style. Two `TabBar`s sharing one navigation region won.

{% include local-video.html src="/assets/images/daily-reflection/responsive-shell.mp4" poster="/assets/images/daily-reflection/responsive-shell-poster.png" caption="The macOS desktop build narrowing past 700px: the side rail gives way to the bottom tab bar, and back again." %}

<figure>
    <a href="/assets/images/daily-reflection/wasm-screenshot.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/wasm-screenshot.png" alt="The WebAssembly build running in a desktop browser, showing the October 30 reading, Live and Let Live, with the vertical tab rail on the left"/></a>
    <figcaption>The same app as a WebAssembly build in the browser, wide enough to get the side rail.</figcaption>
</figure>

**Your sober date survives the upgrade.** This is the one I care about most. On the first launch after updating, the app imports your sober date, notification time, and display preference from the old Xamarin app's storage. The first version of that import was gated on a version number, and the old check parsed `4.0.N` as zero. So it would have quietly never run. It now keys off a flag that only gets set after the import succeeds, and there are tests using the exact version strings the app actually ships.

## Getting It to the Stores

Azure Pipelines is gone, replaced by GitHub Actions. A push to a `release/*` branch builds signed Android and iOS packages plus desktop zips, then waits for my manual approval. Only after I click the button does it submit to App Store Connect, upload to Google Play, and cut the GitHub release. Every merge to `master` that touches app code also ships a signed build to the Play internal track and TestFlight, with no approval, so problems show up on a device and not in a store submission.

The Android and iOS store packages are Native AOT, which landed in Uno Platform 6.6. The [Native AOT docs][native-aot-docs] are the place to start if you're curious.

The store listings live in the repo now too. The description, feature graphic, and screenshots sit under `fastlane/`, and a separate workflow with its own approval gate uploads them through [fastlane][fastlane] without shipping a build. Apple's side has a catch: the listing text belongs to an app version and can only be edited while one is editable. With none, the upload fails and the new text rides out with the next release.

I'd love to tell you the first release went smoothly. It did not. There were a handful of pre-releases first. Then the App Store refused the 4.0.36 submission because the release notes weren't going to the right localization. Google Play flagged 4.0.37 for an unshrunk DEX file, so 4.0.39 turns on R8 and takes the code from roughly 11 MB down to about 4 MB. And because 4.0.37 was still in review when the 4.0.39 release ran, the upload step renamed the version Apple was reviewing, so the pipeline now refuses to start while a submission is pending. Each of those was a small fix, but they all had to land before the stable releases could go out. And they're out now.

<figure>
    <a href="/assets/images/daily-reflection/store-listings.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/store-listings.png" alt="The live AA Daily Reflection listings side by side, the App Store on the left and Google Play on the right, both showing the new store screenshots"/></a>
</figure>

## What's New in Version 4

The short version for users is that everything carries over, and there's one new thing. If you had the daily reminder on, you might be asked to allow notifications again.

<figure>
    <a href="/assets/images/daily-reflection/new-screens.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/new-screens.png" alt="The rebuilt Daily Reflection app on iOS, showing the reading screen on the left and the secular reading on the right, with the Material bottom tab bar"/></a>
</figure>

The new thing is Secular Readings. Flip a switch in Settings and the app reads from *Beyond Belief: Agnostic Musings for 12 Step Life* instead of Daily Reflections. That's the second screen above. There are also new date and time pickers, and an About link in Settings.

<figure>
    <a href="/assets/images/daily-reflection/new-screens-sober-settings.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/new-screens-sober-settings.png" alt="The Sober Time tab counting years, months, and days from a sample sober date, and the Settings tab with the daily reminder, the Secular Readings switch, and the sober date"/></a>
</figure>

{% include local-video.html src="/assets/images/daily-reflection/app-walkthrough.mp4" poster="/assets/images/daily-reflection/app-walkthrough-poster.png" class="width-half" caption="Version 4 on a Pixel: picking another day, turning on Secular Readings, then the Sober Time tab with a sample date." %}

## The First Round of Feedback

Since the rebuild went out, nearly all of the feedback has been about one thing: the text is too small.

And they're right. The Xamarin app used the iOS defaults, 17 for the body and 28 for the title. After the port, the reading was quietly using Material's 14 and 24. A rebuild is a good way to find out which defaults you'd been relying on without realizing it.

The fix is in 4.0.42, the next update after launch. The reading is sized from the old Xamarin numbers again, and Settings has a new Text Size picker: Normal, Large, Extra Large, and Huge. It scales the reading and the Sober Time tab, and your device's own text size setting still applies on top. Under the hood it's one `TextScale` feed on the model that the XAML multiplies into each of the old base sizes with a tiny converter.

<figure>
    <a href="/assets/images/daily-reflection/text-size.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/text-size.png" alt="The same reading at the Normal and Huge text sizes side by side"/></a>
</figure>

{% include local-video.html src="/assets/images/daily-reflection/text-size.mp4" poster="/assets/images/daily-reflection/text-size-poster.png" class="width-half" caption="The new Text Size picker in Settings, switching the reading to Huge, then Large, then back to Normal." %}

<figure>
    <a href="/assets/images/daily-reflection/tab-labels.png" class="image-popup"><img class="align-center" src="/assets/images/daily-reflection/tab-labels.png" alt="The reading at the largest iOS accessibility text size, with the Reflection, Sober Time, and Settings tab labels still clear of each other"/></a>
</figure>

The same release also fixes tab labels running into each other at the biggest accessibility sizes, and italics rendering upright on the Skia heads. The Roboto package the SDK was pinning had no italic faces.

## The Rough Edges

I want to be honest about what isn't finished, because nobody wins by me pretending otherwise.

- On Skia desktop, content that changes while its tab is hidden can show stale rendering after you switch back. I tried several workarounds and none of them worked. It's tracked in [an Uno issue][uno-24768].
- On Android 16 and up, the Toolkit `NavigationBar` stops the Back button from ever leaving the app, because Uno ignores `Handled` while anything subscribes to `BackRequested`. A callback in `MainActivity` works around it until [the Toolkit issue][toolkit-1651] is fixed. I wrote [a tidbit]({% post_url 2024-03-28-tidbit-back-button %}) on the system back button if you want the background.
- Android Native AOT is still flagged experimental by the .NET for Android SDK. Uno documents it and ships it, and the pipeline has a switch to fall back if I ever need to.
- Desktop notifications aren't supported on macOS and Linux, and the desktop zips are unsigned. The macOS build isn't notarized.
- The date picker can be too quick for its own good. Tap a year in the sober date picker and press OK before it finishes scrolling to it, and the date doesn't update. It's [open on the repo][gh-picker-issue] against 4.0.42.

{% include local-video.html src="/assets/images/daily-reflection/skia-stale-render.mp4" poster="/assets/images/daily-reflection/skia-stale-render-poster.png" caption="The 4.0.39 macOS build: Secular Readings goes off while the Reflection tab is hidden, the shorter reading comes back with overlapping lines and one missing, and a small window resize snaps it back." %}

The MAUI and Avalonia heads stayed in the pilot repo. They did their job, which was to teach me something.

## What Recovery Taught Me About Shipping Software

I said at the top that the two are tangled together, so let me close there.

One day at a time is not a low bar. It's an admission that the only unit of progress you actually control is today's. You can't ship the whole rebuild today, but you can migrate one screen, close one gap, get one more test green. String enough of those together and you look up and the thing is real.

The first Uno build was ugly: flattened text, missing features, a race condition. The old me, in code and out of it, would have either called it done because it compiled or thrown the whole thing out because it wasn't perfect. Recovery taught me the version in between. It's allowed to be ugly, and you're allowed to keep working it. Write the gaps down honestly, then close them one at a time.

And I didn't rebuild this alone. A few years ago I'd have insisted on doing every line by hand out of stubbornness. Handing the grunt work to the agents and the Uno docs while keeping the decisions for myself is a version of asking for help I can actually stomach, and it's one I had to learn as a person long before I learned it in a codebase.

## Conclusion

Daily Reflection is a tiny app. It'll never top a chart and it was never supposed to. But it's the truest thing I've built, because it came straight out of the practice that keeps me well, and rebuilding it has quietly become its own kind of practice.

If you're a developer sitting on an aging Xamarin app, I'd genuinely encourage you to try driving a migration with an agent and a docs MCP. It's a great way to learn where these tools shine and where they still need a human. And if you happen to need a daily reading and a day counter in your pocket, version 4 is live on both stores now.

If any of the recovery part of this resonated with you, my inbox and the [Uno Discord][uno-discord] are always open. You're not alone in it.

One day at a time. Catch you in the next one :wave:

[^uitest]: RIP
[^fun]: Yes, DI is fun, shut up.

## Additional Resources

- [Daily Reflection on GitHub][gh-daily-reflection]
- [The pilot repo (MAUI, Uno, Avalonia)][gh-daily-reflection-ports]
- [AA Daily Reflection on the App Store][app-store]
- [Daily Reflection on Google Play][play-store]
- [Uno Platform Native AOT][native-aot-docs]
- [Seed Color Customization][seed-colors-docs]

[gh-daily-reflection]: https://github.com/kazo0/DailyReflection
[gh-daily-reflection-ports]: https://github.com/kazo0/DailyReflection-ports
[gh-prompt]: https://github.com/kazo0/DailyReflection/blob/a6b8e56/prompt.md
[gh-picker-issue]: https://github.com/kazo0/DailyReflection/issues/78
[app-store]: https://apps.apple.com/us/app/aa-daily-reflection/id1536494178
[play-store]: https://play.google.com/store/apps/details?id=com.kazo0.dailyreflection
[native-aot-docs]: https://platform.uno/docs/articles/features/native-aot.html
[seed-colors-docs]: https://platform.uno/docs/articles/external/uno.toolkit.ui/doc/material-getting-started.html#seed-color-customization
[uno-24768]: https://github.com/unoplatform/uno/issues/24768
[toolkit-1651]: https://github.com/unoplatform/uno.toolkit.ui/issues/1651
[fastlane]: https://fastlane.tools/
[uno-discord]: https://platform.uno/discord
[daily-reflection]: https://kazo0.dev/daily-reflection/
[xamarin-essentials-interfaces]: https://www.nuget.org/packages/Xamarin.Essentials.Interfaces/
[app-store]: https://apps.apple.com/us/app/aa-daily-reflection/id1536494178
[google-play]: https://play.google.com/store/apps/details?id=com.kazo0.dailyreflection
[gh-genlog]: https://github.com/kazo0/DailyReflection-ports/blob/c2310615b824429d83fbf050e836516ba49397e9/heads/DailyReflection.Uno/genlog.md
[gh-gap-analysis]: https://github.com/kazo0/DailyReflection-ports/blob/c2310615b824429d83fbf050e836516ba49397e9/docs/ANALYSIS.md#10-deep-gap-analysis--uno-port-vs-original-xamarinforms-app

{% include links.md %}
