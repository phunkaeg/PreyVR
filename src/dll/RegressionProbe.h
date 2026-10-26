#pragma once
#include <string>
#include <string_view>
namespace preyvr::dll {
// Publications, Win32 module identity and existing guarded ownership reads;
// no engine calls/setters. Observation is armed separately on the main drain.
// Correlation token is mandatory so stale results cannot satisfy a runner wait.
std::string RegressionStateJson(std::string_view request);
}
