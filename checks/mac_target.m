// A small app for test_mac_apps.py. It writes every click into the file that is given as argument, so the test knows what really happened.
#import <Cocoa/Cocoa.h>
static NSString *out;
static void note(NSString *t) {
    NSFileHandle *f = [NSFileHandle fileHandleForWritingAtPath:out];
    [f seekToEndOfFile];
    [f writeData:[[t stringByAppendingString:@"\n"] dataUsingEncoding:NSUTF8StringEncoding]];
    [f closeFile];
}
@interface Target : NSObject <NSApplicationDelegate>
@property NSWindow *w;
@end
@implementation Target
- (NSButton *)button:(NSString *)t x:(int)x y:(int)y help:(NSString *)h {
    NSButton *b = [NSButton buttonWithTitle:t target:self action:@selector(hit:)];
    b.frame = NSMakeRect(x, y, 150, 30);
    if (h) { b.toolTip = h; b.accessibilityHelp = h; }
    [self.w.contentView addSubview:b];
    return b;
}
- (void)hit:(NSButton *)b {
    note(b.title);
    if ([b.title isEqual:@"Ask me"]) {
        NSAlert *a = [NSAlert new];
        a.messageText = @"Delete the account?";
        a.informativeText = @"All files are gone.";
        [a addButtonWithTitle:@"OK"];
        [a addButtonWithTitle:@"Cancel"];
        [a beginSheetModalForWindow:self.w completionHandler:^(NSModalResponse r) { note(r == NSAlertFirstButtonReturn ? @"SHEET OK" : @"SHEET CANCEL"); }];
    }
}
- (void)applicationDidFinishLaunching:(NSNotification *)n {
    self.w = [[NSWindow alloc] initWithContentRect:NSMakeRect(200, 300, 520, 320) styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskResizable | NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
    self.w.title = @"Veronica target";
    self.w.releasedWhenClosed = NO;
    NSTextField *f = [[NSTextField alloc] initWithFrame:NSMakeRect(20, 270, 300, 24)];
    f.placeholderString = @"Message";
    [self.w.contentView addSubview:f];
    [self button:@"Save" x:20 y:20 help:nil];
    [self button:@"Delete account" x:180 y:20 help:nil];
    [self button:@"Go" x:340 y:20 help:@"Deletes the account"];
    [self button:@"Ask me" x:20 y:60 help:nil];
    [self button:@"Off" x:180 y:60 help:nil].enabled = NO;
    [self button:@"Send" x:340 y:60 help:nil].keyEquivalent = @"\r";
    [self button:@"Empty Trash" x:20 y:100 help:nil];
    [self.w makeKeyAndOrderFront:nil];
    [self.w makeFirstResponder:f];
    [NSApp activateIgnoringOtherApps:YES];
    note(@"ready");
}
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)a { return YES; }
@end
int main(int c, const char **v) {
    out = NSProcessInfo.processInfo.environment[@"TARGET_OUT"] ?: [NSBundle.mainBundle.bundlePath stringByAppendingString:@".txt"];
    [NSFileManager.defaultManager createFileAtPath:out contents:nil attributes:nil];
    NSApplication *a = NSApplication.sharedApplication;
    a.activationPolicy = NSApplicationActivationPolicyRegular;
    Target *t = [Target new];
    a.delegate = t;
    // like every normal app: cmd + A works only through the menu Edit
    NSMenu *bar = [NSMenu new], *edit = [[NSMenu alloc] initWithTitle:@"Edit"];
    [bar addItem:[NSMenuItem new]];                          // the first one is always the menu of the app
    NSMenuItem *item = [NSMenuItem new];
    [bar addItem:item];
    item.submenu = edit;
    [edit addItemWithTitle:@"Select All" action:@selector(selectAll:) keyEquivalent:@"a"];
    a.mainMenu = bar;
    [a run];
}
