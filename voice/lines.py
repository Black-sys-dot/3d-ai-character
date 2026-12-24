"""What she says: name of the line, the recording it is cut from (voice/takes), about where it lies there (seconds), and the words.
Recorded with ElevenLabs (voice "Auri Cute", eleven_v4). tools/voice/cut.py makes the finished files from this."""
LINES = [
    ("hi1", "hi", .10, 1.70, "oh hi hi"), ("hi2", "hi", 2.20, 5.10, "hey you took you long enough"), ("hi3", "hi", 6.40, 9.00, "hi i wasn't waiting for you okay"), ("hi4", "hi", 9.60, 11.84, "hello hello did you miss me"),
    ("pat1", "pat", .0, 4.10, "eh hey okay just a little more"), ("pat2", "pat", 4.80, 8.50, "hehe i'm not a cat you know"), ("pat3", "pat", 9.30, 12.0, "mmm that's nice"), ("pat4", "pat", 12.50, 17.20, "hey my hair fine keep going"),
    ("down1", "down", .0, 3.52, "wah hey hey hey get me down"), ("down2", "hang", .0, 2.75, "whoa whoa whoa hey put me down"), ("down3", "hang", 3.70, 7.70, "everything is upside down get me down get me down"), ("down4", "hang", 8.70, 11.20, "hey this is not funny"),
    ("up1", "hang", 12.10, 14.70, "hello i'm still up here"), ("up2", "hang", 15.60, 18.40, "ugh my head feels funny"), ("up3", "hang", 19.20, 21.76, "are you just going to leave me like this"),
    ("hmph1", "annoyed", .0, .75, "hmph"), ("hmph2", "annoyed", 1.40, 3.40, "hmph whatever"), ("hmph3", "annoyed", 4.0, 7.40, "hmph i'm not talking to you"), ("hmph4", "annoyed", 7.95, 10.05, "hmph so mean"), ("peek1", "annoyed", 10.90, 12.30, "what"), ("peek2", "annoyed", 12.75, 14.32, "are you still looking"),
    ("pull1", "pull", .0, 1.80, "hey let go"), ("pull2", "pull", 3.0, 6.0, "ow ow ow not so hard"), ("pull3", "pull", 7.1, 9.5, "wait wait where are we going"), ("free1", "pull", 10.5, 12.75, "phew finally"), ("free2", "pull", 13.8, 15.3, "don't do that again"),
    ("poke1", "pull", 16.2, 17.1, "hey"), ("poke2", "pull", 18.0, 18.9, "what"), ("poke3", "pull", 19.9, 21.6, "stop poking me"),
    ("idle1", "idle", .0, 2.65, "so what are you working on"), ("idle2", "idle", 3.3, 5.5, "i'm bored"), ("idle3", "idle", 6.3, 8.25, "are you even listening to me"), ("idle4", "idle", 8.8, 10.7, "don't forget to drink some water"), ("idle5", "idle", 11.4, 14.85, "take a break already i'm not worried or anything"), ("idle6", "idle", 15.5, 18.32, "you've been staring at that screen forever"),
    ("idle7", "idle2", .0, 1.95, "hey look at me"), ("idle8", "idle2", 2.6, 3.75, "hmm"), ("idle9", "idle2", 4.2, 7.2, "hm hm hmm"), ("idle10", "idle2", 7.6, 9.2, "pay attention to me"), ("idle11", "idle2", 9.85, 11.7, "it's so quiet today"),
    ("late1", "idle2", 12.2, 15.6, "you should go to sleep"), ("late2", "idle2", 16.1, 17.6, "it's late you know"),
]
