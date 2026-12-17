#import <UIKit/UIKit.h>
#import <GLKit/GLKit.h>
#import <AVFoundation/AVFoundation.h>
#include "runtime.hpp"
#include <cmath>
#include <exception>
namespace hm = hn::mobile;

@interface Game : GLKViewController <AVAudioPlayerDelegate, NSURLSessionTaskDelegate>
@end

@implementation Game {
    EAGLContext* _context;
    NSString* _directory;
    UILabel* _status;
    NSMutableArray<AVAudioPlayer*>* _voices;
    __weak UITouch* _left;
    __weak UITouch* _right;
    CGPoint _anchor, _look;
    float _x, _y, _pitch, _yaw;
    int _flags;
    BOOL _driftHeld;
    BOOL _live, _waiting, _racing;
    NSMutableDictionary<NSString*, AVAudioPlayer*>* _engines;
    NSMutableDictionary<NSString*, NSNumber*>* _volumes;
    NSURLSession* _transport;
    NSURL* _remote;
    NSString* _token;
    NSTimeInterval _retry;
}
- (BOOL)prefersStatusBarHidden {
    return YES;
}
- (BOOL)prefersHomeIndicatorAutoHidden {
    return YES;
}
- (void)loadView {
    _context = [[EAGLContext alloc] initWithAPI:kEAGLRenderingAPIOpenGLES3];
    GLKView* view = [[GLKView alloc] initWithFrame:UIScreen.mainScreen.bounds context:_context];
    view.drawableDepthFormat = GLKViewDrawableDepthFormat24;
    view.multipleTouchEnabled = YES;
    view.delegate = self;
    self.view = view;
}
- (void)viewDidLoad {
    [super viewDidLoad];
    self.preferredFramesPerSecond = 60;
    _status = [[UILabel alloc] init];
    _status.textColor = UIColor.whiteColor;
    _status.shadowColor = UIColor.blackColor;
    _status.numberOfLines = 3;
    _status.translatesAutoresizingMaskIntoConstraints = NO;
    [self.view addSubview:_status];
    UILayoutGuide* guide = self.view.safeAreaLayoutGuide;
    [_status.leadingAnchor constraintEqualToAnchor:guide.leadingAnchor constant:20].active = YES;
    [_status.topAnchor constraintEqualToAnchor:guide.topAnchor constant:10].active = YES;
    [_status.widthAnchor constraintLessThanOrEqualToAnchor:guide.widthAnchor multiplier:.9].active = YES;
    _voices = [NSMutableArray array];
    _directory = [NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"game"];
    NSString* file =
        [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES).firstObject
            stringByAppendingPathComponent:@"save.json"];
    try {
        [EAGLContext setCurrentContext:_context];
        hm::boot(_directory.UTF8String, file.UTF8String);
        auto keys = hm::bindings();
        _racing = !keys.empty() && keys[0] == '#';
        if (_racing) {
            keys.erase(0, 1);
            _engines = [NSMutableDictionary dictionary];
            _volumes = [NSMutableDictionary dictionary];
        }
        auto address = hm::endpoint();
        if (!address.empty()) {
            NSString* key = @(address.c_str());
            _remote = [NSURL URLWithString:key];
            _transport =
                [NSURLSession sessionWithConfiguration:NSURLSessionConfiguration.ephemeralSessionConfiguration
                                              delegate:self
                                         delegateQueue:NSOperationQueue.mainQueue];
            NSUserDefaults* prefs = NSUserDefaults.standardUserDefaults;
            _token = [prefs stringForKey:key];
            if (!_token) {
                NSString* ids = [NSUUID.UUID.UUIDString stringByAppendingString:NSUUID.UUID.UUIDString];
                _token = [ids.lowercaseString stringByReplacingOccurrencesOfString:@"-" withString:@""];
                [prefs setObject:_token forKey:key];
            }
        }
        NSMutableArray* labels = [NSMutableArray arrayWithObjects:@"Jump", @"Use", @"↺", nil];
        if (_racing) {
            labels[0] = @"Drift";
            labels[1] = @"Recover";
        }
        for (char ch : keys)
            [labels addObject:[NSString stringWithFormat:@"%c", ch]];
        UIScrollView* bar = [[UIScrollView alloc] init];
        bar.translatesAutoresizingMaskIntoConstraints = NO;
        [self.view addSubview:bar];
        [bar.trailingAnchor constraintEqualToAnchor:guide.trailingAnchor constant:-12].active = YES;
        [bar.bottomAnchor constraintEqualToAnchor:guide.bottomAnchor constant:-12].active = YES;
        [bar.widthAnchor constraintEqualToAnchor:guide.widthAnchor multiplier:.54].active = YES;
        [bar.heightAnchor constraintEqualToConstant:56].active = YES;
        bar.contentSize = CGSizeMake((labels.count - (_remote ? 1 : 0)) * 76, 56);
        for (NSUInteger j = 0; j < labels.count; j++) {
            UIButton* b = [UIButton buttonWithType:UIButtonTypeSystem];
            if (_remote && j == 2) continue;
            b.frame = CGRectMake((j - (_remote && j > 2 ? 1 : 0)) * 76, 0, 70, 54);
            b.backgroundColor = [UIColor colorWithWhite:.05 alpha:.64];
            [b setTitleColor:UIColor.whiteColor forState:UIControlStateNormal];
            [b setTitle:labels[j] forState:UIControlStateNormal];
            b.tag = 1 << j;
            if(_racing && j==0)
                [b addTarget:self action:@selector(lift:) forControlEvents:UIControlEventTouchUpInside | UIControlEventTouchUpOutside | UIControlEventTouchCancel];
            [b addTarget:self action:@selector(press:) forControlEvents:UIControlEventTouchDown];
            [bar addSubview:b];
        }
        _live = YES;
        NSNotificationCenter* center = NSNotificationCenter.defaultCenter;
        [center addObserver:self
                   selector:@selector(suspend:)
                       name:UIApplicationWillResignActiveNotification
                     object:nil];
        [center addObserver:self
                   selector:@selector(resume:)
                       name:UIApplicationDidBecomeActiveNotification
                     object:nil];
    } catch (const std::exception& e) {
        _status.text = @(e.what());
    }
}
- (void)lift:(UIButton*)button { _driftHeld=NO; }
- (void)press:(UIButton*)button {
    if(_racing && button.tag==1)_driftHeld=YES;
    _flags |= int(button.tag);
}
- (void)suspend:(NSNotification*)notification {
    self.paused = YES;
    _left = _right = nil;
    _driftHeld=NO;
    _x = _y = _pitch = _yaw = 0;
    for (AVAudioPlayer* p in _voices)
        [p pause];
    try {
        hm::save();
    } catch (const std::exception& e) {
        _status.text = @(e.what());
    }
}
- (void)resume:(NSNotification*)notification {
    self.paused = NO;
    for (AVAudioPlayer* p in _voices)
        [p play];
}
- (void)touchesBegan:(NSSet<UITouch*>*)touches withEvent:(UIEvent*)event {
    for (UITouch* t in touches) {
        CGPoint p = [t locationInView:self.view];
        if (p.x < self.view.bounds.size.width * .46) {
            _left = t;
            _anchor = p;
        } else {
            _right = t;
            if (_racing) _y = 1;
            _look = p;
        }
    }
}
- (void)touchesMoved:(NSSet<UITouch*>*)touches withEvent:(UIEvent*)event {
    CGFloat height = self.view.bounds.size.height;
    for (UITouch* t in touches) {
        CGPoint p = [t locationInView:self.view];
        if (_left == t) {
            CGFloat x = p.x - _anchor.x, y = _anchor.y - p.y, d = fmax(height * .14, hypot(x, y));
            _x = x / d;
            if (!_racing) _y = y / d;
        }
        if (_right == t) {
            if (_racing) {
                _y = fmax(-1, fmin(1, 1 + (_look.y - p.y) / (height * .09)));
                continue;
            }
            _pitch -= (p.y - _look.y) * 100 / height;
            _yaw -= (p.x - _look.x) * 100 / height;
            _look = p;
        }
    }
}
- (void)touchesEnded:(NSSet<UITouch*>*)touches withEvent:(UIEvent*)event {
    for (UITouch* t in touches) {
        if (_left == t) {
            _left = nil;
            _x = 0;
            if (!_racing) _y = 0;
        }
        if (_right == t) {
            _right = nil;
            if (_racing) _y = 0;
        }
    }
}
- (void)touchesCancelled:(NSSet<UITouch*>*)touches withEvent:(UIEvent*)event {
    [self touchesEnded:touches withEvent:event];
}
- (void)audioPlayerDidFinishPlaying:(AVAudioPlayer*)player successfully:(BOOL)ok {
    [_voices removeObject:player];
}
- (void)URLSession:(NSURLSession*)session
                          task:(NSURLSessionTask*)task
    willPerformHTTPRedirection:(NSHTTPURLResponse*)response
                    newRequest:(NSURLRequest*)request
             completionHandler:(void (^)(NSURLRequest*))completionHandler {
    completionHandler(nil);
}
- (void)exchange {
    if (!_remote || _waiting || NSDate.timeIntervalSinceReferenceDate < _retry) return;
    auto body = hm::upload();
    NSMutableURLRequest* request = [NSMutableURLRequest requestWithURL:_remote];
    request.HTTPMethod = @"POST";
    request.timeoutInterval = 9;
    request.HTTPBody = [NSData dataWithBytes:body.data() length:body.size()];
    [request setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    [request setValue:_token forHTTPHeaderField:@"X-Haeon-Profile"];
    _waiting = YES;
    [[_transport dataTaskWithRequest:request
                   completionHandler:^(NSData* data, NSURLResponse* response, NSError* error) {
                     self->_waiting = NO;
                     if (error || [(NSHTTPURLResponse*)response statusCode] != 200 || !data.length ||
                         data.length > 8388608) {
                         self->_retry = NSDate.timeIntervalSinceReferenceDate + 1;
                         return;
                     }
                     try {
                         self->_retry = 0;
                         hm::receive(std::string((const char*)data.bytes, data.length));
                     } catch (const std::exception& e) {
                         self->_live = NO;
                         self->_status.text = @(e.what());
                     }
                   }] resume];
}
- (void)glkView:(GLKView*)view drawInRect:(CGRect)rect {
    if (!_live || !view.drawableWidth || !view.drawableHeight) return;
    try {
        auto text = hm::frame(int(view.drawableWidth), int(view.drawableHeight), self.timeSinceLastDraw, _x, _y,
                              _pitch, _yaw, _flags|(_driftHeld?1:0));
        _flags = 0;
        _pitch = _yaw = 0;
        [self exchange];
        _status.text = _retry ? @"Reconnecting..." : @(text.c_str());
        auto data = hm::audio();
        if (data.size() > 2) {
            NSData* json = [NSData dataWithBytes:data.data() length:data.size()];
            for (NSDictionary* s in [NSJSONSerialization JSONObjectWithData:json options:0 error:nil]) {
                if (s[@"pitch"]) {
                    for (NSString* k in _engines) {
                        _engines[k].volume = [_volumes[k] floatValue] * [s[k] floatValue];
                        if ([k isEqualToString:@"motor"])
                            _engines[k].rate = fmax(.5, fmin(2, [s[@"pitch"] floatValue]));
                    }
                    continue;
                }
                NSURL* url = [NSURL fileURLWithPath:[_directory stringByAppendingPathComponent:s[@"file"]]];
                AVAudioPlayer* p = [[AVAudioPlayer alloc] initWithContentsOfURL:url error:nil];
                if (p) {
                    p.volume = fmin(1, pow(10, [s[@"db"] floatValue] / 20));
                    p.numberOfLoops = [s[@"loop"] boolValue] ? -1 : 0;
                    p.delegate = self;
                    if (_racing && p.numberOfLoops < 0) {
                        NSString* key = s[@"id"];
                        AVAudioPlayer* prev = _engines[key];
                        if (prev) {
                            [prev stop];
                            [_voices removeObject:prev];
                        }
                        _engines[key] = p;
                        _volumes[key] = @(p.volume);
                        p.enableRate = YES;
                        p.volume = 0;
                    }
                    [_voices addObject:p];
                    [p play];
                }
            }
        }
    } catch (const std::exception& e) {
        _live = NO;
        _status.text = @(e.what());
    }
}
@end
@interface App : UIResponder <UIApplicationDelegate>
@property(nonatomic, strong) UIWindow* window;
@end
@implementation App
- (BOOL)application:(UIApplication*)app didFinishLaunchingWithOptions:(NSDictionary*)options {
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController = [Game new];
    [self.window makeKeyAndVisible];
    return YES;
}
@end
int main(int argc, char** argv) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass(App.class));
    }
}
