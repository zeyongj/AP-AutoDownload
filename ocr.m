// Local macOS Vision. One page on stdin, UTF-8 text on stdout.
#import <Foundation/Foundation.h>
#import <Vision/Vision.h>
int main(void) {
    @autoreleasepool {
        NSData *input = [[NSFileHandle fileHandleWithStandardInput] readDataToEndOfFile];
        if (input.length == 0) return 2;
        VNRecognizeTextRequest *req = [[VNRecognizeTextRequest alloc] init];
        req.recognitionLevel = VNRequestTextRecognitionLevelAccurate;
        req.recognitionLanguages = @[@"en-US", @"zh-Hans", @"zh-Hant"];
        req.usesLanguageCorrection = NO;
        VNImageRequestHandler *handler = [[VNImageRequestHandler alloc] initWithData:input options:@{}];
        NSError *err = nil;
        if (![handler performRequests:@[req] error:&err]) return 3;
        for (VNRecognizedTextObservation *obs in req.results) {
            VNRecognizedText *v = [[obs topCandidates:1] firstObject];
            if (v) printf("%s\n", v.string.UTF8String);
        }
        return 0;
    }
}
