"""
UrbanMove Taxi Services - CA2 Distributed Digital Transactions
Author : Tsolmon Jargalsaikhan (2024520) - CCT College Dublin

Compiles and deploys UrbanMoveTaxi.sol to a local Ganache blockchain with
web3.py, then runs every scenario of the smart contract:
  * successful flows (booking, escrow, payment release, rating, cancellations,
    dispute resolution, automatic driver claim, emergency pause)
  * expected failures (access control and state-machine reverts)
and prints balances, events and contract state as evidence.

Run:  ./scripts/run_demo.sh     (or)   python scripts/deploy_and_demo.py
Requires Ganache running:  ganache -p 7545 --chain.chainId 1337 -a 10 -e 100 -d
"""

import json
import sys
from pathlib import Path

from web3 import Web3
from web3.exceptions import ContractLogicError
from web3.logs import DISCARD

RPC_URL = "http://127.0.0.1:7545"
ROOT = Path(__file__).resolve().parent.parent
CONTRACT_FILE = ROOT / "contracts" / "UrbanMoveTaxi.sol"
BUILD_FILE = ROOT / "build" / "UrbanMoveTaxi.json"
SOLC_VERSION = "0.8.20"

RIDE_STATUS = ["None", "Requested", "Accepted", "InProgress", "Completed",
               "Paid", "Cancelled", "Disputed", "Resolved"]
DRIVER_STATUS = ["None", "Pending", "Verified", "Suspended"]

passed = 0
failed = 0


def line(char="=", width=78):
    print(char * width)


def header(title):
    print()
    line()
    print(f"  {title}")
    line()


def eth(wei):
    return f"{Web3.from_wei(wei, 'ether'):.4f} ETH"


def check(condition, message):
    global passed, failed
    if condition:
        passed += 1
        print(f"   [PASS] {message}")
    else:
        failed += 1
        print(f"   [FAIL] {message}")


def compile_contract():
    """Compile with py-solc-x; fall back to a saved build if offline."""
    try:
        import solcx
        if SOLC_VERSION not in [str(v) for v in solcx.get_installed_solc_versions()]:
            print(f"Installing solc {SOLC_VERSION} ...")
            solcx.install_solc(SOLC_VERSION)
        out = solcx.compile_standard(
            {
                "language": "Solidity",
                "sources": {"UrbanMoveTaxi.sol": {"content": CONTRACT_FILE.read_text()}},
                "settings": {
                    "optimizer": {"enabled": True, "runs": 200},
                    "evmVersion": "shanghai",
                    "outputSelection": {"*": {"*": ["abi", "evm.bytecode.object"]}},
                },
            },
            solc_version=SOLC_VERSION,
        )
        c = out["contracts"]["UrbanMoveTaxi.sol"]["UrbanMoveTaxi"]
        artifact = {"abi": c["abi"], "bytecode": c["evm"]["bytecode"]["object"]}
        BUILD_FILE.parent.mkdir(exist_ok=True)
        BUILD_FILE.write_text(json.dumps(artifact, indent=2))
        print(f"Compiled with solc {SOLC_VERSION} (optimizer 200, EVM shanghai)")
        return artifact
    except Exception as exc:
        if BUILD_FILE.exists():
            print(f"solc unavailable ({type(exc).__name__}); using saved build {BUILD_FILE.name}")
            return json.loads(BUILD_FILE.read_text())
        raise


def send(fn, sender, value=0, label=""):
    tx_hash = fn.transact({"from": sender, "value": value})
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    gas = receipt["gasUsed"]
    print(f"   tx {label:<28} status={receipt['status']}  gas={gas:<7} block={receipt['blockNumber']}")
    return receipt


def reason_of(err):
    for arg in getattr(err, "args", ()):
        if isinstance(arg, dict) and arg.get("reason"):
            return arg["reason"]
    text = str(err)
    return text.split("revert ")[-1].split("'")[0] if "revert " in text else text[:90]


def expect_revert(fn, sender, expected, value=0, label=""):
    try:
        fn.transact({"from": sender, "value": value})
        check(False, f"{label}: expected revert '{expected}' but it succeeded")
    except (ContractLogicError, ValueError) as err:
        reason = reason_of(err)
        print(f"   revert {label:<25} -> \"{reason}\"")
        check(expected in reason, f"reverted with '{expected}'")


def show_events(receipt, *names):
    for name in names:
        for ev in getattr(contract.events, name)().process_receipt(receipt, errors=DISCARD):
            args = {}
            for k, v in dict(ev["args"]).items():
                if k in ("fare", "driverAmount", "platformFee", "refund",
                         "cancellationFee", "passengerRefund"):
                    v = eth(v)
                elif isinstance(v, (bytes, bytearray)):
                    v = "0x" + v.hex()
                args[k] = v
            print(f"   event {name}: {args}")


def ride_status(ride_id):
    return RIDE_STATUS[contract.functions.getRide(ride_id).call()[6]]


def new_completed_ride(fare_eth=1):
    send(contract.functions.requestRide(pickup, dropoff), passenger,
         Web3.to_wei(fare_eth, "ether"), "requestRide")
    rid = contract.functions.rideCount().call()
    send(contract.functions.acceptRide(rid), driver, label="acceptRide")
    send(contract.functions.startRide(rid), driver, label="startRide")
    send(contract.functions.completeRide(rid), driver, label="completeRide")
    return rid


w3 = Web3(Web3.HTTPProvider(RPC_URL))
if not w3.is_connected():
    sys.exit(f"Cannot connect to Ganache at {RPC_URL}. Start it first.")

admin, driver, passenger, driver2 = w3.eth.accounts[:4]

header("UrbanMove Taxi Services - Smart Contract Demo (CA2)")
print(f"Network   : Ganache  chainId={w3.eth.chain_id}  block={w3.eth.block_number}")
print(f"Admin     : {admin}  (UrbanMove Taxi Services)")
print(f"Driver    : {driver}")
print(f"Passenger : {passenger}")
print(f"Driver 2  : {driver2}  (unverified, used for negative tests)")

artifact = compile_contract()
Factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
receipt = w3.eth.wait_for_transaction_receipt(Factory.constructor().transact({"from": admin}))
contract = w3.eth.contract(address=receipt["contractAddress"], abi=artifact["abi"])
print(f"Deployed  : {contract.address}  gas={receipt['gasUsed']}")
check(contract.functions.admin().call() == admin, "admin is UrbanMove account")

licence = contract.functions.hashData("SPSV-DUB-2026-001", 2026).call()
pickup = contract.functions.hashData("Dublin Airport T1", 11).call()
dropoff = contract.functions.hashData("Heuston Station", 22).call()
print(f"Licence hash (privacy by design): 0x{licence.hex()}")
print(f"Pickup hash  : 0x{pickup.hex()}")
print(f"Dropoff hash : 0x{dropoff.hex()}")

header("1. Driver registration and verification")
r = send(contract.functions.registerDriver(licence), driver, label="registerDriver")
show_events(r, "DriverRegistered")
expect_revert(contract.functions.acceptRide(1), driver, "Ride does not exist",
              label="accept before any ride")
expect_revert(contract.functions.verifyDriver(driver), passenger, "Only UrbanMove admin",
              label="non-admin verifies")
r = send(contract.functions.verifyDriver(driver), admin, label="verifyDriver")
show_events(r, "DriverVerified")
status = DRIVER_STATUS[contract.functions.drivers(driver).call()[0]]
check(status == "Verified", f"driver status = {status}")
expect_revert(contract.functions.registerDriver(licence), driver, "Driver already registered",
              label="double registration")
expect_revert(contract.functions.registerDriver(licence), admin,
              "Admin cannot register as driver", label="admin as driver")

header("2. Booking, escrow and payment release (happy path)")
expect_revert(contract.functions.requestRide(pickup, dropoff), passenger,
              "Fare must be greater than zero", value=0, label="zero fare")
fare = Web3.to_wei(1, "ether")
r = send(contract.functions.requestRide(pickup, dropoff), passenger, fare, "requestRide (1 ETH)")
show_events(r, "RideRequested")
check(contract.functions.getContractBalance().call() == fare, "1 ETH locked in escrow")

send(contract.functions.registerDriver(licence), driver2, label="registerDriver (driver 2)")
expect_revert(contract.functions.acceptRide(1), driver2, "Only verified drivers",
              label="unverified driver")
r = send(contract.functions.acceptRide(1), driver, label="acceptRide")
show_events(r, "RideAccepted")
expect_revert(contract.functions.completeRide(1), driver, "Ride not in progress",
              label="complete before start")
r = send(contract.functions.startRide(1), driver, label="startRide")
show_events(r, "RideStarted")
expect_revert(contract.functions.cancelRide(1), passenger,
              "Ride cannot be cancelled at this stage", label="cancel in progress")
r = send(contract.functions.completeRide(1), driver, label="completeRide")
show_events(r, "RideCompleted")
expect_revert(contract.functions.confirmAndPay(1), driver, "Only the ride passenger",
              label="driver confirms own pay")

driver_before = w3.eth.get_balance(driver)
admin_before = w3.eth.get_balance(admin)
r = send(contract.functions.confirmAndPay(1), passenger, label="confirmAndPay")
show_events(r, "PaymentReleased")
check(w3.eth.get_balance(driver) - driver_before == Web3.to_wei(0.9, "ether"),
      "driver received 0.9000 ETH (90%)")
check(w3.eth.get_balance(admin) - admin_before == Web3.to_wei(0.1, "ether"),
      "UrbanMove received 0.1000 ETH platform fee (10%)")
check(ride_status(1) == "Paid", f"ride 1 status = {ride_status(1)}")

header("3. Passenger rating")
expect_revert(contract.functions.rateDriver(1, 6), passenger, "Stars must be 1-5",
              label="6 stars")
r = send(contract.functions.rateDriver(1, 5), passenger, label="rateDriver (5 stars)")
show_events(r, "DriverRated")
expect_revert(contract.functions.rateDriver(1, 4), passenger, "Ride already rated",
              label="rate twice")
rating = contract.functions.getDriverRating(driver).call()
check(rating == 500, f"average rating = {rating / 100:.2f} stars")

header("4. Cancellations and refunds")
send(contract.functions.requestRide(pickup, dropoff), passenger, fare, "requestRide (ride 2)")
r = send(contract.functions.cancelRide(2), passenger, label="cancel before accept")
show_events(r, "RideCancelled")
check(ride_status(2) == "Cancelled", "ride 2 cancelled with full 1 ETH refund")

send(contract.functions.requestRide(pickup, dropoff), passenger, fare, "requestRide (ride 3)")
send(contract.functions.acceptRide(3), driver, label="acceptRide (ride 3)")
d_before = w3.eth.get_balance(driver)
r = send(contract.functions.cancelRide(3), passenger, label="late cancel by passenger")
show_events(r, "RideCancelled")
check(w3.eth.get_balance(driver) - d_before == Web3.to_wei(0.1, "ether"),
      "driver compensated 0.1000 ETH (10% late-cancellation fee)")

send(contract.functions.requestRide(pickup, dropoff), passenger, fare, "requestRide (ride 4)")
send(contract.functions.acceptRide(4), driver, label="acceptRide (ride 4)")
r = send(contract.functions.cancelRide(4), driver, label="driver cancels")
show_events(r, "RideCancelled")

header("5. Dispute raised by passenger and resolved by UrbanMove")
rid = new_completed_ride()
r = send(contract.functions.raiseDispute(rid), passenger, label="raiseDispute")
show_events(r, "DisputeRaised")
expect_revert(contract.functions.resolveDispute(rid, 50), driver, "Only UrbanMove admin",
              label="driver resolves dispute")
expect_revert(contract.functions.resolveDispute(rid, 150), admin, "Percent must be 0-100",
              label="invalid percent")
r = send(contract.functions.resolveDispute(rid, 50), admin, label="resolveDispute 50/50")
show_events(r, "DisputeResolved")
check(ride_status(rid) == "Resolved", f"ride {rid} status = Resolved")

header("6. Automatic payment claim by driver (passenger unresponsive)")
rid = new_completed_ride()
expect_revert(contract.functions.claimPayment(rid), driver, "Confirmation window still open",
              label="claim too early")
w3.provider.make_request("evm_increaseTime", [121])
w3.provider.make_request("evm_mine", [])
print("   ... 2 minutes pass (evm_increaseTime) ...")
r = send(contract.functions.claimPayment(rid), driver, label="claimPayment")
show_events(r, "PaymentReleased")
check(ride_status(rid) == "Paid", f"ride {rid} paid via driver claim")

header("7. Driver suspension and emergency pause")
r = send(contract.functions.suspendDriver(driver), admin, label="suspendDriver")
show_events(r, "DriverSuspended")
send(contract.functions.requestRide(pickup, dropoff), passenger, fare, "requestRide")
rid = contract.functions.rideCount().call()
expect_revert(contract.functions.acceptRide(rid), driver, "Only verified drivers",
              label="suspended driver accepts")
send(contract.functions.verifyDriver(driver), admin, label="re-verify driver")
send(contract.functions.cancelRide(rid), passenger, label="cancel (refund)")
r = send(contract.functions.setPaused(True), admin, label="setPaused(true)")
show_events(r, "PausedStateChanged")
expect_revert(contract.functions.requestRide(pickup, dropoff), passenger,
              "Bookings are paused", value=fare, label="book while paused")
send(contract.functions.setPaused(False), admin, label="setPaused(false)")
try:
    w3.eth.send_transaction({"from": passenger, "to": contract.address, "value": fare})
    check(False, "plain ETH transfer should be rejected")
except (ContractLogicError, ValueError) as err:
    print(f"   revert plain ETH transfer        -> \"{reason_of(err)}\"")
    check("Use requestRide" in reason_of(err), "plain ETH transfers rejected")

header("8. Final contract state")
print(f"   Total rides          : {contract.functions.rideCount().call()}")
for i in range(1, contract.functions.rideCount().call() + 1):
    ride = contract.functions.getRide(i).call()
    print(f"   Ride {i}: status={RIDE_STATUS[ride[6]]:<10} fare={eth(ride[3])}")
d = contract.functions.drivers(driver).call()
print(f"   Driver completed rides: {d[2]}   rating: {contract.functions.getDriverRating(driver).call() / 100:.2f}")
print(f"   Escrow balance left   : {eth(contract.functions.getContractBalance().call())}")
check(contract.functions.getContractBalance().call() == 0, "no funds stuck in escrow")

line()
print(f"  RESULT: {passed} checks passed, {failed} failed")
line()
sys.exit(1 if failed else 0)
