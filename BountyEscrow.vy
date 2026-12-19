#pragma version ==0.4.3

struct Bounty:
    owner: address
    claimer: address
    reward: uint256
    desc: String[100]
    settled: bool

event BountyPublished:
    bounty_id: indexed(uint256)
    owner: indexed(address)
    reward: uint256
    desc: String[100]

event BountyClaimed:
    bounty_id: indexed(uint256)
    claimer: indexed(address)

event BountyConfirmed:
    bounty_id: indexed(uint256)
    claimer: indexed(address)
    reward: uint256

event BountyCancelled:
    bounty_id: indexed(uint256)
    owner: indexed(address)
    refund: uint256

bounties: public(HashMap[uint256, Bounty])
next_id: public(uint256)

@deploy
def __init__():
    self.next_id = 1

@external
@payable
def publish(desc: String[100]) -> uint256:
    assert msg.value > 0, "reward required"
    bounty_id: uint256 = self.next_id
    self.bounties[bounty_id] = Bounty(
        owner=msg.sender,
        claimer=empty(address),
        reward=msg.value,
        desc=desc,
        settled=False,
    )
    self.next_id += 1
    log BountyPublished(bounty_id=bounty_id, owner=msg.sender, reward=msg.value, desc=desc)
    return bounty_id

@external
def claim(bounty_id: uint256):
    b: Bounty = self.bounties[bounty_id]
    assert b.owner != empty(address), "bounty not found"
    assert msg.sender != b.owner, "owner cannot claim"
    assert b.claimer == empty(address), "already claimed"
    assert not b.settled, "already settled"
    self.bounties[bounty_id].claimer = msg.sender
    log BountyClaimed(bounty_id=bounty_id, claimer=msg.sender)

@external
def confirm(bounty_id: uint256):
    b: Bounty = self.bounties[bounty_id]
    assert b.owner != empty(address), "bounty not found"
    assert msg.sender == b.owner, "only owner"
    assert b.claimer != empty(address), "no claimer yet"
    assert not b.settled, "already settled"
    self.bounties[bounty_id].settled = True
    self.bounties[bounty_id].reward = 0
    send(b.claimer, b.reward)
    log BountyConfirmed(bounty_id=bounty_id, claimer=b.claimer, reward=b.reward)

@external
def cancel(bounty_id: uint256):
    b: Bounty = self.bounties[bounty_id]
    assert b.owner != empty(address), "bounty not found"
    assert msg.sender == b.owner, "only owner"
    assert b.claimer == empty(address), "already claimed"
    assert not b.settled, "already settled"
    self.bounties[bounty_id].settled = True
    self.bounties[bounty_id].reward = 0
    send(msg.sender, b.reward)
    log BountyCancelled(bounty_id=bounty_id, owner=msg.sender, refund=b.reward)