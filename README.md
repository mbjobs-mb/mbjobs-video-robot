# mbjobs.in video robot

Makes the 9 am and 4 pm job videos every day on GitHub's free computers, so no computer or phone has to be open.

- It reads `https://mbjobs.in/portal/api/reelplan.php` (job posters since the last video, your start / end clips, music).
- It makes one tall MP4 with ffmpeg and puts `reel.mp4`, `thumb.jpg` and `day.txt` on the release called **today**.
- mbjobs.in fetches it from `https://github.com/<you>/<this repository>/releases/download/today` and posts it at its time.
- It does nothing when the video times or "Video robot" are switched off in Admin > Comms > Message timings.
- No passwords or keys are kept here.

## Speaking presenter (20 Dec 2026)

- Choose a presenter in Admin > Comms > Message timings > Presenter in the robot video (your own people from AI video studio > Presenters).
- The website writes a short script from today's jobs and makes the voice. The robot uses **SadTalker** (free, Apache 2.0) on GitHub's
  computers to move the lips, eyes and head with the voice, and puts the presenter in a round frame at the bottom left of the same video.
- The face is made in parts on several free GitHub computers at the same time (about 7 seconds of voice each), then joined, so a
  25-second presenter is ready in about 25 minutes. The robot starts at 7:00 am (for 9 am) and 2:00 pm (for 4 pm), with a second try 45 minutes later.
- If the presenter cannot be made, the video is made as before (posters and music), with the voice kept.

## Test run

Actions > Make the daily video > Run workflow (Test run ticked). It uses `test/plan.json` (SadTalker's own sample face and voice) and puts
the video on the release called **test**. The website never fetches from **test**.
